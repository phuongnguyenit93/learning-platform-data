# Kiểm tra thứ tự ưu tiên giữa các nguồn Helm values

Khi một giá trị trong `values-dev.yaml` không xuất hiện ở manifest cuối, nguyên nhân có thể là một lớp cấu hình khác đang ghi đè. Trong Argo CD, values không chỉ đến từ file: Application còn có `values`, `valuesObject` và `parameters`. Muốn sửa đúng nơi, cần xác định lớp đang thắng và kiểm tra kết quả render.

Bài học hướng dẫn cách truy vết một khóa qua từng nguồn, phân biệt merge với thay thế và thực hành bằng chart chỉ tạo ConfigMap. Bạn có thể kiểm tra toàn bộ bài trước khi sync workload.

Các repository, namespace và dữ liệu trong ví dụ phục vụ thực hành. Chuẩn bị project, kết nối repository và quyền phù hợp nếu tạo Application trong cluster.

## 1. Xác định năm nguồn cấu hình chính

| Nguồn | Nơi khai báo | Mục đích thường gặp |
| --- | --- | --- |
| Giá trị mặc định | `values.yaml` trong chart | Cấu hình cơ sở của chart |
| Các file values | `spec.source.helm.valueFiles` | Cấu hình chung và từng môi trường |
| YAML dạng chuỗi | `spec.source.helm.values` | Một khối values nhúng trong Application |
| Đối tượng values | `spec.source.helm.valuesObject` | Values có cấu trúc trong Application |
| Parameters | `spec.source.helm.parameters` | Ghi đè các khóa cụ thể |

Nếu dùng `spec.sources`, cấu hình Helm nằm trong phần tử source tương ứng. Không cộng dồn tùy tiện `spec.source` và `spec.sources`: khi dùng mảng `sources`, phần `source` đơn được bỏ qua. Xem [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Các lớp values này tạo đầu vào cho Helm. Chart vẫn quyết định khóa nào được sử dụng và template sử dụng khóa đó ra sao. Một khóa hợp lệ trong YAML nhưng không được chart tham chiếu có thể không làm thay đổi tài nguyên nào.

## 2. Thứ tự ưu tiên cần nhớ

Từ thấp đến cao:

~~~text
values.yaml mặc định của chart
    < valueFiles theo thứ tự khai báo
    < values
    < valuesObject
    < parameters
~~~

Trong `valueFiles`, file nằm sau có ưu tiên cao hơn file trước đối với khóa trùng. Parameters ghi đè các giá trị từ file và cấu hình inline. Quy tắc được mô tả tại [Argo CD Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Ví dụ:

~~~yaml
helm:
  valueFiles:
    - values-common.yaml
    - values-dev.yaml
  valuesObject:
    replicaCount: 4
  parameters:
    - name: replicaCount
      value: "5"
~~~

Nếu các nguồn thấp hơn đặt `replicaCount` là `1`, `2` hoặc `3`, parameter vẫn chọn `5` cho đầu vào render. Sửa file dev thành `6` sẽ không thắng parameter đó.

Thứ tự xuất hiện của các trường `parameters`, `valueFiles` và `valuesObject` trong YAML Application không thay đổi ưu tiên giữa chúng. Đưa khối `valueFiles` xuống cuối manifest không làm nó thắng parameters.

Cần đọc quy tắc trên cùng một ngoại lệ quan trọng: **`valuesObject` và `values` không phải hai file inline luôn được merge nối tiếp**.

## 3. Khi có valuesObject, values bị bỏ qua toàn bộ

Xét cấu hình cố ý có cả hai:

~~~yaml
helm:
  values: |
    replicaCount: 4
    inlineOnly: from-values
  valuesObject:
    replicaCount: 5
~~~

Khi `valuesObject` được sử dụng, phần `values` dạng chuỗi bị bỏ qua. Vì vậy:

- `replicaCount` nhận giá trị `5` trước khi xét parameters.
- `inlineOnly: from-values` không được đưa vào đầu vào render từ khối `values`.
- Nếu chart hoặc valueFiles có `inlineOnly`, giá trị có thể đến từ các nguồn đó.

Không nên giải thích rằng chỉ những khóa trùng nhau trong `values` mới bị `valuesObject` ghi đè. Tài liệu Argo CD nêu rõ việc bỏ qua `values`; cách chọn một trong hai nội dung inline cũng thể hiện trong [mã nguồn xử lý Helm values](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/values.go).

Trong cấu hình duy trì lâu dài, nên chọn một dạng inline rõ ràng. Chỉ dùng cả hai trong bài thực hành để chứng minh hành vi. Một `valuesObject` được thêm vào về sau có thể vô tình loại bỏ các khóa trước đó chỉ được khai báo trong `values`.

## 4. Merge theo khóa không đồng nghĩa nối mọi dữ liệu

Khi kết hợp các lớp values, cần quan sát loại dữ liệu:

- Scalar như chuỗi, số hoặc boolean được giá trị ưu tiên cao hơn thay thế.
- Map được kết hợp theo khóa nếu cấu trúc tương thích.
- List thường được thay thế bởi list ưu tiên cao hơn, không tự ghép theo trường `name`.

Các quy tắc này được mô tả trong [mã nguồn Helm coalescing](https://github.com/helm/helm/blob/v3.18.4/pkg/chartutil/coalesce.go). Khi thay phiên bản công cụ, vẫn cần kiểm tra với chart thực tế, nhất là khi có thay đổi loại dữ liệu.

Ví dụ map trong file common:

~~~yaml
service:
  type: ClusterIP
  port: 8080
labels:
  owner: platform
  environment: shared
~~~

File dev:

~~~yaml
service:
  port: 8082
labels:
  environment: dev
~~~

Kết quả mong đợi:

~~~yaml
service:
  type: ClusterIP
  port: 8082
labels:
  owner: platform
  environment: dev
~~~

Chỉ override `service.port` không làm mất `service.type` trong ví dụ map tương thích này.

Với list:

~~~yaml
# values-common.yaml
allowedOrigins:
  - https://common-a.example.com
  - https://common-b.example.com
~~~

~~~yaml
# values-dev.yaml
allowedOrigins:
  - https://dev.example.com
~~~

Kết quả là list chỉ có `https://dev.example.com`. Nếu dev cần cả ba phần tử, phải khai báo danh sách mong muốn đầy đủ hoặc sử dụng thiết kế chart hỗ trợ cách tổ chức khác.

Không áp dụng quy tắc merge của Kubernetes strategic merge patch cho Helm values. Một list values có phần tử `name` chưa đủ để Helm tự coi `name` là khóa ghép.

## 5. Chuẩn bị chart quan sát values

Tạo cấu trúc trong repository thực hành:

~~~text
labs/values-precedence/
├── Chart.yaml
├── values.yaml
├── values-common.yaml
├── values-dev.yaml
└── templates/
    └── observed-values.yaml
~~~

`Chart.yaml`:

~~~yaml
apiVersion: v2
name: values-precedence
description: Chart quan sat thu tu uu tien Helm values
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

`values.yaml`:

~~~yaml
replicaCount: 1
image:
  repository: registry.example.com/orders-api
  tag: chart-default
service:
  type: ClusterIP
  port: 8080
labels:
  owner: chart-author
inlineOnly: chart-fallback
objectOnly: chart-fallback
allowedOrigins:
  - https://default.example.com
~~~

`values-common.yaml`:

~~~yaml
replicaCount: 2
image:
  tag: common
service:
  port: 8081
labels:
  owner: platform
allowedOrigins:
  - https://common-a.example.com
  - https://common-b.example.com
~~~

`values-dev.yaml`:

~~~yaml
replicaCount: 3
image:
  tag: dev
service:
  port: 8082
labels:
  environment: dev
allowedOrigins:
  - https://dev.example.com
~~~

`templates/observed-values.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-observed
data:
  replicaCount: {{ .Values.replicaCount | toString | quote }}
  imageRepository: {{ .Values.image.repository | quote }}
  imageTag: {{ .Values.image.tag | quote }}
  serviceType: {{ .Values.service.type | quote }}
  servicePort: {{ .Values.service.port | toString | quote }}
  inlineOnly: {{ .Values.inlineOnly | quote }}
  objectOnly: {{ .Values.objectOnly | quote }}
  labelsJson: {{ .Values.labels | toJson | quote }}
  allowedOriginsJson: {{ .Values.allowedOrigins | toJson | quote }}
~~~

Chart chỉ tạo ConfigMap. Các khóa `replicaCount`, `image` và `service` là dữ liệu quan sát trong bài; nó không tạo Deployment, kéo image hay mở Service. Điều này giúp tập trung vào việc xác định values cuối cùng.

Các giá trị của `ConfigMap.data` được đưa ra dưới dạng chuỗi, kể cả số. Việc template chuyển thành chuỗi phục vụ đúng kiểu dữ liệu của ConfigMap; không nên suy ra mọi trường số của Kubernetes cũng cần được quote.

## 6. Application dùng đầy đủ các lớp để thử nghiệm

Sau khi chart đã được commit, cấu hình Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: values-precedence-dev
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: labs/values-precedence
    helm:
      releaseName: values-demo
      valueFiles:
        - values-common.yaml
        - values-dev.yaml
      values: |
        replicaCount: 4
        image:
          tag: inline-values
        inlineOnly: from-values
      valuesObject:
        replicaCount: 5
        image:
          tag: values-object
        objectOnly: from-object
        labels:
          team: orders
      parameters:
        - name: replicaCount
          value: "6"
        - name: image.tag
          value: parameter-tag
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: values-lab
~~~

Thay repository bằng nơi chứa chart. Project `labs` phải cho phép đúng nguồn, đích và kind ConfigMap; namespace `values-lab` cần có sẵn nếu không có cơ chế tạo namespace riêng.

Ví dụ chưa bật auto-sync. Cả `values` và `valuesObject` chỉ cùng xuất hiện để kiểm tra ngoại lệ đã nêu. Trong cấu hình thật, chọn dạng inline cần duy trì.

Với chart trong Git, `valueFiles` ở ví dụ là đường dẫn tương đối từ thư mục `spec.source.path`. Tên file không mang ý nghĩa môi trường tự động: Helm không đọc file dev chỉ vì Application có đuôi `-dev`. Phải khai báo file cần dùng. Tham khảo các trường tại [Application Specification — Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 7. Tính kết quả trước khi xem render

Với Application trên, dự đoán:

| Khóa | Giá trị cuối cho render | Nguồn quyết định |
| --- | --- | --- |
| `replicaCount` | `6` | Parameter |
| `image.repository` | `registry.example.com/orders-api` | Mặc định chart, không có lớp cao hơn đổi khóa này |
| `image.tag` | `parameter-tag` | Parameter |
| `service.type` | `ClusterIP` | Mặc định chart |
| `service.port` | `8082` | File dev nằm sau file common |
| `inlineOnly` | `chart-fallback` | Khối values bị bỏ qua; trở về nguồn còn lại |
| `objectOnly` | `from-object` | valuesObject |
| `labels.owner` | `platform` | File common |
| `labels.environment` | `dev` | File dev |
| `labels.team` | `orders` | valuesObject |
| `allowedOrigins` | List có một origin dev | File dev thay thế list trước đó |

Điểm cần chú ý nhất là `inlineOnly`. Nếu kết quả dự đoán là `from-values`, bạn đang coi `values` và `valuesObject` như hai lớp merge thông thường.

Các map `image` và `labels` cho thấy override một nhánh không làm mất mọi nhánh còn lại. List `allowedOrigins` lại cho thấy một hành vi khác.

Khi xem `labelsJson`, thứ tự các khóa JSON không phải điều kiện để kết luận đúng sai. Cần so sánh nội dung khóa và giá trị; thứ tự biểu diễn map có thể không giống ví dụ trong tài liệu.

## 8. Dùng ma trận thử nghiệm để chứng minh lớp thắng

Tạo từng biến thể từ cùng chart và ghi lại desired manifests. Mỗi hàng dưới đây mô tả chính xác các lớp được giữ, không phải thao tác xóa tùy ý trên một Application sản xuất.

| Lần thử | Lớp đầu vào | replicaCount | image.tag | inlineOnly |
| --- | --- | --- | --- | --- |
| A | Chỉ chart mặc định | `1` | `chart-default` | `chart-fallback` |
| B | Chart + common + dev | `3` | `dev` | `chart-fallback` |
| C | B + values, không valuesObject, không parameters | `4` | `inline-values` | `from-values` |
| D | B + values + valuesObject, không parameters | `5` | `values-object` | `chart-fallback` |
| E | Đầy đủ như Application mẫu | `6` | `parameter-tag` | `chart-fallback` |
| F | E nhưng bỏ riêng parameter image.tag | `6` | `values-object` | `chart-fallback` |

Hai thử nghiệm bổ sung:

**Đảo thứ tự file.** Giữ các lớp inline và parameters như lần E, nhưng đặt `values-dev.yaml` trước `values-common.yaml`. `service.port` phải thành `8081` và `allowedOrigins` trở thành list common. `replicaCount` vẫn là `6` vì parameter giữ quyền ưu tiên cao hơn.

**Đổi file dev trong khi parameter còn tồn tại.** Sửa `replicaCount` trong file dev thành một số khác, ví dụ `9`. Với Application lần E, kết quả vẫn là `6`. Sau khi bỏ parameter tương ứng, vẫn cần xét `valuesObject` trước khi kỳ vọng giá trị dev xuất hiện.

Đây là cách kiểm tra có bằng chứng: chọn một khóa, dự đoán nguồn thắng, thay đúng một điều kiện và so sánh render. Không cần sync mỗi lần để biết Helm đã chọn đầu vào nào.

## 9. Đối chiếu bằng Helm cục bộ

Có thể bắt đầu từ:

~~~powershell
helm lint ./labs/values-precedence
helm template values-demo ./labs/values-precedence --namespace values-lab
helm template values-demo ./labs/values-precedence --namespace values-lab -f ./labs/values-precedence/values-common.yaml -f ./labs/values-precedence/values-dev.yaml
~~~

Hai lệnh render cuối tương ứng lần A và B. Lệnh `helm template` tạo đầu ra manifest cục bộ, không cài release. Việc render không thay thế xác minh trên môi trường Argo CD. Xem [helm template](https://helm.sh/docs/helm/helm_template/).

Để mô phỏng lần E, tạo một file tạm `values-object-lab.yaml` chứa đúng nội dung `valuesObject`:

~~~yaml
replicaCount: 5
image:
  tag: values-object
objectOnly: from-object
labels:
  team: orders
~~~

Sau đó chạy từ vị trí có file tạm:

~~~powershell
helm template values-demo ./labs/values-precedence --namespace values-lab -f ./labs/values-precedence/values-common.yaml -f ./labs/values-precedence/values-dev.yaml -f ./values-object-lab.yaml --set replicaCount=6 --set-string image.tag=parameter-tag
~~~

Không đưa thêm nội dung khối `values` vào một file `-f` khi mô phỏng lần E. Argo CD đã bỏ qua khối đó vì có `valuesObject`. Nếu bạn truyền cả hai như hai file độc lập ở local, phép thử không còn tương đương Application.

Để so sánh đáng tin cậy, cần cùng chart, dependencies, giá trị, release name, namespace và các tham số ảnh hưởng render. Phiên bản Helm và ngữ cảnh API Kubernetes cũng có thể ảnh hưởng template. Không lấy việc máy cá nhân render ra một YAML để kết luận Argo CD đã nhận cùng đầu vào.

Mã wrapper Helm của Argo CD thể hiện các file values có thứ tự và nội dung inline được chuyển thành file values bổ sung; xem [Argo CD Helm command wrapper](https://github.com/argoproj/argo-cd/blob/master/util/helm/cmd.go). Đây là thông tin hỗ trợ giải thích, không yêu cầu bạn sửa mã Argo CD khi gặp xung đột values.

## 10. Kiểm tra kết quả thực tế do Argo CD tạo

Với Application thực hành đã tồn tại:

~~~powershell
argocd app get values-precedence-dev
argocd app get values-precedence-dev --hard-refresh
argocd app manifests values-precedence-dev
argocd app diff values-precedence-dev
~~~

`argocd app manifests` cho thấy desired Kubernetes manifests do Argo CD tạo từ nguồn, giúp đối chiếu với bảng dự đoán. Xem [lệnh app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Ba nguồn bằng chứng cần tách biệt:

| Nơi kiểm tra | Cho biết điều gì? |
| --- | --- |
| Application spec và nguồn cấu hình | Các lớp đầu vào nào được khai báo |
| Desired manifests | Chart đã render các giá trị thành tài nguyên ra sao |
| Live resources | Cluster hiện đang có cấu hình nào |

Nếu desired ConfigMap đã có `replicaCount: "6"` nhưng live ConfigMap vẫn là `"3"`, trước hết kiểm tra Application đã sync chưa. Nếu desired vẫn là `"3"`, điều tra đầu vào và render trước khi sửa live.

Hard refresh có thể giúp đọc lại dữ liệu nguồn và bỏ qua cache liên quan; nó không tự sửa file values. Trên Application bật auto-sync, việc phát hiện diff mới có thể kích hoạt triển khai theo chính sách hiện có. Bài thực hành dùng Application chưa bật auto-sync để quan sát trước.

Không chỉ nhìn phần parameters trên UI để kết luận đó là toàn bộ effective values. Giao diện có thể không thể hiện đầy đủ mọi lớp hoặc mọi giá trị từ file. Manifest cuối cùng và source thực tế cần được kiểm tra cùng nhau.

Chỉ sync sau khi desired manifests đúng phạm vi bạn muốn triển khai. Với bài này, đầu ra cần là ConfigMap `values-demo-observed` có dữ liệu đúng bảng dự đoán.

## 11. Kiểu dữ liệu có thể làm kết quả khác kỳ vọng

Thứ tự ưu tiên trả lời “nguồn nào thắng”; kiểu dữ liệu trả lời “giá trị thắng được hiểu là gì”.

Trong `valuesObject`:

~~~yaml
valuesObject:
  featureEnabled: false
  labelText: "false"
  servicePort: 8080
  versionText: "1.20"
~~~

Ở đây boolean `false` khác chuỗi `"false"`; số `8080` khác chuỗi `"8080"`. Template và schema chart quyết định kiểu cần có. Xem [Helm YAML Techniques](https://helm.sh/docs/chart_template_guide/yaml_techniques/).

Trong parameters:

~~~yaml
parameters:
  - name: featureEnabled
    value: "false"
  - name: labelText
    value: "false"
    forceString: true
~~~

Trường `value` trong Application là chuỗi đầu vào, nhưng parameter thông thường có thể được Helm parser chuyển thành boolean hoặc số. `forceString: true` yêu cầu dùng ngữ nghĩa chuỗi tương ứng `--set-string`. Chỉ thêm dấu nháy quanh `value: "false"` ở YAML Application không thay thế chức năng `forceString`.

Đừng ép chuỗi cho tất cả parameters. Nếu chart mong số hoặc boolean, ép chuỗi có thể làm schema validation thất bại hoặc khiến biểu thức template hoạt động khác. Chọn kiểu theo hợp đồng chart và kiểm tra kết quả render.

Một trường hợp liên quan là template dùng hàm `default`: giá trị boolean `false` có thể bị xem là empty trong ngữ nghĩa của hàm và được thay bằng mặc định. Khi đó values đã merge đúng nhưng template xử lý khác điều bạn nghĩ. Cần đọc template hoặc tài liệu chart, không kết luận ngay rằng Argo CD chọn sai ưu tiên. Xem [Helm default và empty](https://helm.sh/docs/chart_template_guide/function_list/#default).

## 12. Null, khóa trùng và cấu trúc sai

**Null không giống vắng mặt.** Trong quá trình kết hợp values với mặc định chart, `null` có thể dùng để loại bỏ một khóa mặc định. Ví dụ chuyển một probe từ `httpGet` sang `exec` có thể cần loại bỏ nhánh cũ, nếu chart được thiết kế theo cách đó. Xem [Helm Values Files — Deleting a default key](https://helm.sh/docs/chart_template_guide/values_files/#deleting-a-default-key).

Không dùng `null` như cách “bỏ override và quay về mặc định” chung cho mọi chart. Muốn bỏ một override, thường cần loại bỏ mục override tại nguồn và render lại; khác với chủ động truyền null.

**Khóa YAML trùng không phải thiết kế lớp cấu hình.** Một số parser lấy giá trị xuất hiện sau, parser khác có thể cảnh báo hoặc từ chối. Tránh:

~~~yaml
replicaCount: 2
replicaCount: 7
~~~

Tương tự, giữ một mục parameter có thẩm quyền cho mỗi khóa. Tài liệu mô tả trường hợp parameter cùng tên lấy giá trị sau, nhưng việc cố ý tạo nhiều mục, trộn ép kiểu và tham số file làm khó xác định ý định vận hành. Chuẩn hóa cấu hình thay vì phụ thuộc vào trùng lặp.

**Thay đổi kiểu của một nhánh cần được điều tra.** Nếu lớp dưới có `service` là map mà lớp trên đặt thành chuỗi, một template đọc `.Values.service.port` có thể lỗi. Chưa có Kubernetes manifest để sync không đồng nghĩa cần tăng quyền cluster; lỗi có thể nằm ngay ở dữ liệu render.

Nếu chart có `values.schema.json`, dùng lỗi schema để xác định giá trị không phù hợp. Không tắt schema validation chỉ để bỏ qua một lỗi kiểu chưa hiểu.

## 13. Values từ repository khác vẫn theo thứ tự file

Ví dụ chart và values nằm ở hai nguồn:

~~~yaml
spec:
  sources:
    - repoURL: https://charts.example.com
      chart: orders
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $config/environments/common.yaml
          - $config/environments/dev/orders.yaml
        valuesObject:
          replicaCount: 4
    - repoURL: https://git.example.com/platform/environment-values.git
      targetRevision: main
      ref: config
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

`ref: config` ánh xạ biến `$config` đến gốc repository values. Đường dẫn tham chiếu bắt đầu bằng biến đó; nó không tự tương đối với thư mục chart. Source values không đặt `path` trong mẫu này nên chỉ cung cấp values, không được yêu cầu tạo thêm tài nguyên Kubernetes.

Dù file ở repository khác, thứ tự trong `valueFiles` vẫn quyết định file nào thắng khi trùng khóa. `valuesObject` và parameters của source Helm vẫn có thể ghi đè những file đó. Xem [Helm value files from external Git repository](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

Đây là precedence của values trong một lần render chart. Nó khác quy tắc nhiều source cùng tạo một Kubernetes resource rồi resource của source sau được chọn. Đừng dùng vị trí source trong mảng như cách giải thích ưu tiên của từng file values.

Để tái tạo lần triển khai, ghi lại cả phiên bản chart lẫn revision repository values. Khóa chart version nhưng để values thay đổi trên branch vẫn cho phép kết quả render đổi theo thời gian.

## 14. Các nguồn bổ sung và đường dẫn dễ bị bỏ sót

Ngoài năm lớp chính, Argo CD hỗ trợ `fileParameters`, tương ứng việc lấy nội dung file cho một parameter:

~~~yaml
helm:
  fileParameters:
    - name: applicationConfig
      path: files/application.conf
~~~

Đây không phải việc đọc file đó như một values YAML rồi merge mọi khóa bên trong. Nó gán nội dung file vào khóa `applicationConfig` để chart sử dụng. Các trường và ngữ nghĩa `--set-file` được mô tả trong [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Bảng thứ tự năm nguồn ở đầu bài không dùng để suy ra mọi xung đột khi trộn `fileParameters` và các dạng parameter khác trên cùng khóa. Tránh định nghĩa trùng; nếu đang điều tra một hệ thống có cách trộn đó, đối chiếu phiên bản và lệnh render thực tế.

Nếu repository sử dụng `.argocd-source.yaml` hoặc file override riêng của Application, nó cũng có thể thay đổi cấu hình source được dùng khi render. Vì vậy, Application spec đang nhìn trên màn hình có thể chưa giải thích mọi đầu vào. Xem [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git).

Với `ignoreMissingValueFiles: true`, file thiếu có thể được bỏ qua để các lớp còn lại tiếp tục render. Điều này hữu ích cho override tùy chọn, nhưng cũng có thể che một lỗi gõ sai tên file môi trường. Kiểm tra các file thật sự được dùng trước khi giải thích vì sao giá trị common đang xuất hiện.

Không giả định mọi phiên bản Argo CD có cùng khả năng glob cho `valueFiles`. Khi cần hành vi dễ kiểm chứng, bắt đầu bằng danh sách file tường minh và xác định thứ tự cụ thể.

## 15. Quy trình điều tra một giá trị “không chịu thay đổi”

Thực hiện theo thứ tự:

1. Xác nhận đúng Application, source Helm, cluster và revision đã đọc.
2. Tìm khóa trong chart, file values, nội dung inline và parameters.
3. Kiểm tra có `valuesObject` khiến `values` bị bỏ qua không.
4. Kiểm tra thứ tự file, file bị thiếu, đường dẫn và file override source.
5. Xác định cấu trúc map/list, null và kiểu dữ liệu.
6. Kiểm tra template có thực sự dùng khóa đó hay áp dụng logic khác không.
7. Xem desired manifests rồi mới so sánh live state.
8. Sửa nguồn có thẩm quyền, render lại và đọc diff trước khi sync.

Ví dụ một hotfix cũ:

~~~yaml
parameters:
  - name: image.tag
    value: hotfix-2026-11
    forceString: true
~~~

Sau đó đội phát hành sửa `image.tag` trong `values-dev.yaml` nhưng image mong muốn vẫn không đổi. Cần đánh giá và loại bỏ hoặc cập nhật parameter cũ tại nguồn quản lý Application. Sửa live Deployment hay lặp lại sync không làm file dev thắng parameter.

Nếu Application do ApplicationSet hoặc Application cha tạo ra, thay đổi trực tiếp có thể bị ghi lại. Ghi nhận và sửa tại nguồn sinh Application. Thao tác CLI cập nhật parameter cũng không tự tạo commit trong Git; cần duy trì một nguồn cấu hình rõ ràng.

Values trong Application, đầu ra render và file cấu hình có thể chứa bí mật. Không dùng token hay mật khẩu thật cho bài tập; khi thu thập bằng chứng từ hệ thống thật, giới hạn dữ liệu cần chia sẻ và loại bỏ thông tin nhạy cảm.

Mẫu bảng truy vết một khóa:

| Nguồn | Có khóa? | Giá trị/kiểu | Có được sử dụng? | Vì sao thắng hoặc thua? |
| --- | --- | --- | --- | --- |
| Chart mặc định |  |  |  |  |
| File common |  |  |  |  |
| File môi trường |  |  |  |  |
| values |  |  |  |  |
| valuesObject |  |  |  |  |
| parameters |  |  |  |  |

Bài thực hành hoàn thành khi bạn dự đoán đúng ma trận A–F, chứng minh được ngoại lệ valuesObject bằng khóa `inlineOnly` và xác định nguồn cần sửa khi một parameter cũ che thay đổi trong file môi trường.
