# Vai trò của Helm trong sinh manifest cho Argo CD

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích Helm tham gia ở đâu trong một Application, phân biệt render với triển khai, đọc những đầu vào tạo nên manifest mong muốn và quan sát kết quả trước khi sync. Bạn cũng sẽ thực hành một chart nhỏ để thấy rõ thay đổi values đi qua Argo CD như thế nào.

Bài mở đầu chương **Helm** của module `DEVOPS_ARGO_CD`. Trọng tâm là vai trò của Helm trong luồng xử lý, chưa đi sâu vào toàn bộ ngôn ngữ template hoặc mọi tùy chọn quản lý chart.

## 1. Helm tạo manifest, Argo CD quản lý vòng đời ứng dụng

Trong tích hợp thông thường, Argo CD dùng Helm để render chart bằng cơ chế `helm template`. Argo CD tiếp tục quản lý việc so sánh, đồng bộ và theo dõi ứng dụng. [Helm trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Có thể hình dung:

```text
Chart + values + thông tin render
           ↓ Helm
Kubernetes manifest mong muốn
           ↓ Argo CD
So sánh với tài nguyên live, thực hiện sync theo policy
           ↓ Kubernetes
Các controller đưa workload về trạng thái được khai báo
```

Ví dụ, Helm biến `replicaCount: 2` thành `spec.replicas: 2` trong một Deployment nếu template được viết như vậy. Argo CD nhận manifest đó làm đầu vào để đối chiếu với cluster. Deployment controller của Kubernetes mới là thành phần tiếp tục tạo/quản lý ReplicaSet và Pod.

Không quy mọi kết quả cho một bước “Helm triển khai”. Khi điều tra, cần biết lỗi xảy ra lúc lấy source, render, so sánh, apply hay vận hành workload.

## 2. Chart, values, template và manifest là những đối tượng khác nhau

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Chart | Gói các file mô tả ứng dụng/tài nguyên | Thư mục có Chart.yaml và templates |
| Values | Dữ liệu đầu vào mà template đọc | message, feature.enabled |
| Template | Công thức sinh tài nguyên | Dùng `.Values.message` để điền ConfigMap |
| Manifest render | Kết quả YAML Kubernetes cụ thể | ConfigMap có data.message là một chuỗi |
| Live state | Tài nguyên hiện có trên cluster | ConfigMap đọc được từ Kubernetes API |

Cấu trúc chart có quy ước về metadata, values và templates. [Helm Charts](https://helm.sh/docs/topics/charts/).

Một file values chưa phải manifest có thể gửi trực tiếp tới Kubernetes. Ngược lại, manifest sau render không còn cần những biểu thức như `{{ .Values.message }}` để Kubernetes hiểu.

Tách các lớp này giúp trả lời một câu hỏi thực tế: “Tôi sửa giá trị ở đâu và tài nguyên nào sẽ đổi?” Câu trả lời nằm ở template sử dụng giá trị đó, không chỉ ở tên key trong values.

## 3. Argo CD đặt Helm ở bước sinh desired state

Luồng tổng quát của một Application dùng Helm:

```mermaid
flowchart TD
    S[Application: source, revision và cấu hình Helm] --> R[Repo-server lấy nội dung nguồn]
    R --> H[Helm render chart]
    H --> D[Manifest mong muốn]
    D --> X[Application controller so sánh]
    L[Trạng thái live từ cluster] --> X
    X --> O[Trạng thái sync và diff]
    O --> Y[Sync theo thao tác hoặc policy]
    Y --> K[Kubernetes API và các controller]
```

Repo-server chịu trách nhiệm lấy source và sinh manifest; application-controller theo dõi ứng dụng, so sánh desired với live và thực hiện các hành động đồng bộ phù hợp. [Kiến trúc Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Một số kết quả có thể được cache, vì vậy không nên suy rằng mỗi lần mở trang UI là một lần chạy Helm mới hoàn toàn. Điều cần quan sát là Argo CD đang dùng nguồn/revision và kết quả render nào.

Helm không cần có quyền thay đổi cluster chỉ để render chart tại bước này. Quyền đồng bộ tài nguyên thuộc luồng Argo CD truy cập Kubernetes, cùng những giới hạn project và quyền cluster đã cấu hình.

## 4. Render thành công chưa chứng minh triển khai thành công

Hãy chia các câu hỏi theo tầng:

| Tầng | Câu hỏi kiểm tra |
| --- | --- |
| Lấy source | Chart/revision có tồn tại và đọc được không? |
| Render | Template và values có sinh được manifest không? |
| So sánh | Manifest mong muốn khác live như thế nào? |
| Đồng bộ | Kubernetes có chấp nhận thao tác và tài nguyên không? |
| Vận hành | Workload có sẵn sàng và phục vụ đúng chức năng không? |

Một chart có thể render Deployment dùng API không phù hợp với cluster, image không tồn tại hoặc cấu hình khiến ứng dụng lỗi. YAML được sinh ra thành công mới xác nhận một phần của luồng.

Tương tự, nếu render lỗi trước sync, workload của lần triển khai trước có thể vẫn phục vụ. Không đánh đồng lỗi sinh manifest mới với việc toàn bộ tài nguyên hiện tại đã biến mất.

Lệnh `helm template` local hiển thị kết quả render và không thực hiện đầy đủ kiểm tra phía Kubernetes server theo cách một lần apply thực tế sẽ gặp. [helm template](https://helm.sh/docs/helm/helm_template/).

## 5. Những đầu vào nào ảnh hưởng kết quả render?

Đừng chỉ nhìn một file `values.yaml`. Khi tái hiện kết quả, cần xác định các đầu vào liên quan:

- Nội dung chart và dependency tại revision/version được chọn.
- Giá trị mặc định và các file values được sử dụng.
- Override khai báo trong Application hoặc dữ liệu sinh Application.
- Release name, namespace và khả năng API/Kubernetes được cung cấp cho quá trình render.
- Phiên bản Helm, plugin hoặc công cụ thực sự có trong môi trường sinh manifest.

Ví dụ, laptop đang ở commit A nhưng Application theo nhánh đã tới commit B. Hai bên render khác nhau không chứng minh Helm làm việc ngẫu nhiên. Có thể bạn đang đưa hai tập source khác nhau vào công cụ.

Tương tự, một key vừa có trong value file vừa bị override trên Application có thể cho kết quả khác dự đoán của người chỉ đọc file. Trước khi sửa template, hãy lập lại đầy đủ tập đầu vào đang dùng.

Điểm quan trọng của GitOps là cấu hình mong muốn có thể truy vết. Nếu có override ngoài nguồn Git được review, phải biết nó được quản lý ở đâu và ai có quyền thay đổi.

## 6. Nguồn chart quyết định cách định vị, không đổi vai trò render

Chart có thể nằm trong Git hoặc được phát hành vào Helm repository/OCI registry. Dù lấy theo cách nào, Helm vẫn tham gia tạo manifest để Argo CD sử dụng.

Ví dụ chart nằm trong Git:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: charts/catalog
  helm:
    valueFiles:
      - values-lab.yaml
```

Với chart phát hành trong Helm repository:

```yaml
source:
  repoURL: https://charts.example.com/platform
  chart: catalog
  targetRevision: 0.1.0
```

Ở cấu hình đầu, `targetRevision` chọn phiên bản Git và `path` chọn thư mục chart. Ở cấu hình sau, `chart` cùng version chọn gói đã phát hành. Cùng tên field không có nghĩa Git commit và chart version là một loại định danh. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Các domain example là minh họa. Khi thực hành, dùng nguồn thật có quyền truy cập và đúng cấu trúc, không áp dụng nguyên URL giả định.

## 7. Một chart tối thiểu giúp nhìn rõ quá trình biến đổi

Bài thực hành dùng chart chỉ sinh ConfigMap. Nhờ đó, bạn tập trung vào source → render → diff → sync mà chưa phải xử lý image hay readiness của ứng dụng.

Trong repository thực hành, chuẩn bị:

```text
charts/
└── catalog/
    ├── Chart.yaml
    ├── values.yaml
    ├── values-lab.yaml
    └── templates/
        └── configmap.yaml
```

### Metadata chart

File `charts/catalog/Chart.yaml`:

```yaml
apiVersion: v2
name: catalog
version: 0.1.0
description: Minimal chart for observing Argo CD rendering
type: application
```

`version` mô tả version của chart. Trong ví dụ chart nằm trong Git, Application vẫn chọn source bằng Git revision; metadata version không tự thay cho field đó.

### Giá trị mặc định

File `charts/catalog/values.yaml`:

```yaml
message: Default configuration
feature:
  enabled: false
```

### Giá trị môi trường lab

File `charts/catalog/values-lab.yaml`:

```yaml
message: Configuration for lab
feature:
  enabled: true
```

### Template tài nguyên

File `charts/catalog/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-config
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  featureEnabled: {{ .Values.feature.enabled | quote }}
```

`quote` giúp các giá trị data trở thành chuỗi YAML. Trong ConfigMap, `featureEnabled: "true"` là dữ liệu dạng chuỗi, không phải yêu cầu Kubernetes tự bật một tính năng ứng dụng.

Template này cho thấy một chart không bắt buộc chỉ sinh Deployment. Helm có thể sinh các loại manifest mà chart định nghĩa; tác dụng tiếp theo phụ thuộc loại tài nguyên và những thành phần sử dụng chúng.

## 8. Render local để kiểm tra phép biến đổi

Từ root repository, lệnh một dòng sau tạo manifest trên stdout:

```bash
helm template catalog-render-lab ./charts/catalog --namespace catalog-lab --values ./charts/catalog/values-lab.yaml
```

Phần tài nguyên mong đợi:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-render-lab-config
  namespace: catalog-lab
data:
  message: "Configuration for lab"
  featureEnabled: "true"
```

Có thể xuất hiện comment/header của Helm; chúng không làm thay đổi ý nghĩa tài nguyên. Điều cần đối chiếu là tên, namespace và các giá trị data.

Nếu bỏ `--values`, chart sẽ dùng giá trị mặc định tương ứng. Hãy dự đoán kết quả trước khi chạy: message trở về chuỗi mặc định và featureEnabled trở thành chuỗi `"false"`.

Bước này không tạo ConfigMap trong cluster. Nó xác nhận chart và tập values bạn chọn sinh ra nội dung nào ở môi trường local. Muốn đối chiếu sát với Argo CD, còn cần khớp source, revision và các đầu vào render liên quan.

## 9. Đưa cùng chart vào một Application

Giả định đã có:

- Repository thật chứa chart như trên và Argo CD đọc được.
- AppProject `platform-lab` cho phép nguồn, namespace và loại tài nguyên cần dùng.
- Namespace `catalog-lab` được chuẩn bị trên cluster đích.
- Không có Application khác quản lý ConfigMap cùng định danh.

Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-render-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: charts/catalog
    helm:
      valueFiles:
        - values-lab.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Thay repoURL bằng nguồn thật trước khi đưa cấu hình vào hệ thống. Ví dụ dùng nhánh `main` để dễ theo dõi bài lab; ghi nhận commit đã resolve hoặc chọn commit thật nếu cần giữ cố định nguồn giữa các lượt quan sát.

Không khai báo automated sync trong ví dụ. Theo quy trình lab đang dùng, đưa Application vào Argo CD rồi kiểm tra manifest và diff trước khi sync.

Release name mặc định của Helm trong Argo CD lấy từ tên Application. Trong ví dụ, điều đó phù hợp với lệnh local đã dùng `catalog-render-lab`. Nếu đặt releaseName khác, template dựa trên `.Release.Name` có thể sinh tên khác; cần review tác động trước khi đổi. [Helm release name](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-release-name).

## 10. Quan sát manifest Argo CD thực sự sử dụng

Các lệnh quan sát:

```bash
argocd app get catalog-render-lab --refresh
argocd app manifests catalog-render-lab
argocd app diff catalog-render-lab
```

Lệnh `app manifests` cho phép xem manifest của Application; đối chiếu source/target và những tùy chọn đang dùng khi điều tra. [Command Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Ở lượt đầu, nếu ConfigMap chưa có, diff có thể cho thấy tài nguyên sẽ được tạo. Hãy tìm đúng:

```text
Tên:       catalog-render-lab-config
Namespace: catalog-lab
message:   Configuration for lab
```

Đừng yêu cầu mọi byte đầu ra local và Argo CD phải giống nhau. Có thể có khác biệt metadata theo dõi hoặc định dạng. Điều quan trọng là các field mang ý nghĩa của tài nguyên và nguyên nhân của mọi khác biệt chưa giải thích được.

Sau khi diff đã được chấp thuận trong lab, yêu cầu sync theo quy trình đang dùng. Đọc operation rồi kiểm tra tài nguyên thực tế tại đúng cluster/namespace. Ví dụ, thay `lab-cluster` bằng kubeconfig context thật của đích:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-render-lab-config -o yaml
```

ConfigMap tồn tại với data đúng chứng minh tài nguyên của bài lab đã được đưa vào cluster. Bài không có workload sử dụng ConfigMap, nên không suy ra một ứng dụng nghiệp vụ đang hoạt động từ kết quả này.

## 11. Một thay đổi values đi qua những trạng thái nào?

Sau lần sync đầu thành công, thay message trong `values-lab.yaml`, ví dụ thành `Configuration for lab revision B`, rồi đưa thay đổi vào nguồn Git theo quy trình review.

Trước khi sync lần tiếp theo, có thể gặp:

```text
Git/source mới: message B
Manifest Argo CD render: message B
ConfigMap live: message A
→ Desired và live đang khác nhau
```

Đây là điểm Helm đã làm xong phần tạo nội dung mới nhưng Argo CD chưa nhất thiết áp dụng nó. Application có thể chờ manual sync hoặc điều kiện policy phù hợp.

Khi đồng bộ thành công:

```text
Manifest mong muốn: message B
ConfigMap live:     message B
→ Những field liên quan đã khớp
```

Automated sync và tự sửa drift được điều khiển bằng policy, không phải do chart có file values. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Một ConfigMap đổi cũng không có nghĩa mọi Pod sử dụng nó sẽ tự restart. Khi áp dụng vào ứng dụng thật, cần hiểu cách workload nhận cấu hình và cơ chế rollout tương ứng.

## 12. Vì sao không quản lý song song bằng Helm CLI?

Một Application dùng Helm để render không tương đương với một quy trình `helm install` độc lập do bạn điều hành riêng. Nếu dùng thêm `helm upgrade` hoặc `kubectl apply` để sửa cùng tài nguyên ngoài quy trình nguồn, bạn có thể tạo ra trạng thái live khác desired.

Hệ quả phụ thuộc policy: Argo CD có thể phát hiện drift, chờ xử lý hoặc đồng bộ lại theo cấu hình cho phép. Người vận hành sau đó phải phân biệt thay đổi được review trong source với thay đổi trực tiếp trên cluster.

Các lệnh `helm list`, `helm history` và `helm rollback` của một release Helm riêng cũng không thay cho operation/history của Application. Khi ứng dụng do Argo CD quản lý, hãy bắt đầu điều tra từ source, manifest, operation và live resource của nó.

Nếu chuyển tài nguyên từ quy trình Helm hiện có sang Argo CD, cần kế hoạch quyền sở hữu và vòng đời cụ thể. Không tạo hai cơ chế đồng thời có thẩm quyền thay đổi cùng một tập tài nguyên chỉ vì chúng dùng chung chart.

## 13. Render cần ổn định để diff có ý nghĩa

Một vòng đối soát hữu ích cần giải thích được vì sao desired thay đổi. Nếu cùng các đầu vào được xem là cố định nhưng template lại sinh giá trị ngẫu nhiên hoặc đọc dữ liệu động, diff có thể xuất hiện dù không có thay đổi được review.

Các tình huống cần lưu ý:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Template sinh dữ liệu ngẫu nhiên | Có làm desired đổi giữa các lần render không? |
| Dependency theo mốc di động | Lần render sau có lấy nội dung khác không? |
| Override nằm ngoài Git | Ai quản lý và thay đổi giá trị đó? |
| Laptop và repo-server dùng công cụ khác | Có khác khả năng render hoặc hành vi template không? |
| Template dựa vào thông tin API | Hai bên có nhận cùng thông tin cluster mục tiêu không? |

Không dùng diff ignore rộng chỉ để che kết quả chưa hiểu. Trước tiên xác định field khác nhau đến từ template, đầu vào hay thay đổi của cluster/controller.

Với dữ liệu bí mật, chọn cơ chế quản lý được tổ chức hỗ trợ và thiết kế sao cho render/đối soát có thể kiểm soát. Không đưa mật khẩu thật vào ví dụ values rõ để làm mất diff.

## 14. Chart có hook, CRD hoặc logic đặc biệt cần được đánh giá riêng

Chart thực tế có thể chứa hook Job, CRD, dependency hoặc hành vi dựa vào ngữ cảnh release. Khi chạy dưới Argo CD, không mặc định mọi sự kiện và vòng đời hook giống hệt Helm CLI.

Argo CD ánh xạ nhiều annotation hook Helm sang cơ chế hook của mình; cần đọc danh sách hỗ trợ và kiểm tra thứ tự/vòng đời thực tế trước khi dùng cho migration hoặc tác vụ có tác dụng phụ. [Helm hooks trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

Với CRD và tài nguyên cấp cluster, xem phạm vi quyền, trình tự và kế hoạch nâng cấp phù hợp. Một chart render được nhiều loại tài nguyên không có nghĩa Application nên được cấp toàn quyền để áp dụng chúng.

Chart cũng là code tạo cấu hình. Khi dùng gói bên ngoài, review những tài nguyên được sinh ra, các quyền và thay đổi cấu hình quan trọng trước khi sync vào môi trường có giá trị.

## 15. Điều tra lỗi theo ranh giới trách nhiệm

| Dấu hiệu | Bước bắt đầu kiểm tra |
| --- | --- |
| Không đọc được chart/source | URL, revision/version, credential và mạng của repo-server |
| Parse/template lỗi | Cú pháp template, kiểu dữ liệu và key values được đọc |
| Local đúng nhưng Argo CD khác | Source thực tế, commit, override, namespace, tên và công cụ render |
| Render được nhưng sync bị từ chối | API, quyền project/Kubernetes, namespace và validation |
| Synced nhưng workload lỗi | Trạng thái workload, image, cấu hình chạy và phụ thuộc |
| Diff lặp lại khi source không đổi | Field cụ thể, dữ liệu động và controller sửa live |

Thông báo render lỗi có thể xuất hiện trong điều kiện Application trước khi có operation sync mới. Đọc thông báo đó và manifest có thể lấy được, không khởi động lại workload theo phản xạ.

Refresh giúp yêu cầu cập nhật quan sát; hard refresh liên quan bỏ cache manifest. Chúng không sửa một template sai, tạo credential còn thiếu hoặc bảo đảm API đích hỗ trợ tài nguyên.

## 16. Bài tập củng cố

Với chart ConfigMap của bài, hãy trả lời trước khi thao tác:

1. Nếu chỉ đổi `values.yaml` nhưng `values-lab.yaml` vẫn ghi đè cùng key, message mong muốn có đổi không?
2. Nếu đổi `message` trong file lab, bước nào tạo manifest mới và bước nào thay ConfigMap live?
3. Nếu render local thành công nhưng Argo CD báo không đọc được repository, nên kiểm tra lớp nào?
4. Nếu đổi tên Application, template dựa vào `.Release.Name` có thể sinh định danh gì khác?
5. Vì sao ConfigMap khớp desired chưa chứng minh có ứng dụng nào đang sử dụng nó?

Gợi ý cho câu đầu: xét đầy đủ đầu vào thực tế và kết quả render; không mặc định mọi sửa đổi trong chart đều làm manifest cuối cùng đổi.

Hoàn thành bài khi bạn theo dõi được một giá trị từ **source và values → template → manifest mong muốn → diff → tài nguyên live**, đồng thời chỉ rõ trách nhiệm của Helm, Argo CD và Kubernetes ở từng bước.