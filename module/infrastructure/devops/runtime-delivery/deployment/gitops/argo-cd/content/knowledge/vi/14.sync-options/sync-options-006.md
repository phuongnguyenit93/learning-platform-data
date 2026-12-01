# Giới hạn bỏ qua schema validation theo trường hợp đã xác minh

`Validate=false` là ngoại lệ cho cách công cụ đồng bộ kiểm tra manifest, không phải cách yêu cầu Kubernetes chấp nhận mọi nội dung. Khi một lỗi schema xuất hiện, cần xác định đúng tầng báo lỗi và chứng minh vì sao bỏ bước kiểm tra tương ứng là phù hợp với resource đó.

Một ngoại lệ có căn cứ thường gắn với API có dữ liệu mở hoặc một quy trình server-side apply quản lý một phần object đã tồn tại. Một lỗi gõ tên trường, sai kiểu dữ liệu, thiếu CRD hoặc bị admission từ chối cần cách xử lý khác. Bài này giúp giới hạn ngoại lệ và kiểm chứng kết quả bằng cả thông báo API lẫn object được trả về.

## 1. Nhận diện các tầng kiểm tra

Một manifest đi qua nhiều bước trước khi thành trạng thái sống:

~~~text
Git / Helm / Kustomize / plugin
               |
               v
Đọc YAML/JSON và tạo manifest
               |
               v
Nhận diện API group, version, kind và discovery
               |
               v
Kiểm tra schema theo cơ chế của công cụ
               |
               v
Yêu cầu tới Kubernetes API
               |
               v
Giải mã, validation, admission và quy tắc API
               |
               v
Lưu object, controller xử lý và cập nhật status
~~~

Sơ đồ mô tả các trách nhiệm, không phải cam kết mọi phiên bản thực hiện đúng một thứ tự nội bộ như nhau. Đặc biệt, công cụ hiện đại có thể dùng kiểm tra field ở phía API server thay cho một phần kiểm tra cục bộ.

`Validate=false` không sửa template Helm bị lỗi cú pháp, không tạo CRD còn thiếu, không cấp quyền API và không tắt controller admission của cluster.

Muốn chọn đúng ngoại lệ, đọc đầy đủ lỗi: resource nào, trường nào, thông báo từ thành phần nào và bước nào chưa thực hiện được.

## 2. Ý nghĩa của Validate=false trong Argo CD

Ví dụ trên một resource:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Validate=false
~~~

Argo CD dùng option này để điều khiển validation trong đường đồng bộ tương ứng. Tài liệu mô tả nó với ngữ cảnh `kubectl apply --validate=false`, trong đó một số API có dữ liệu mở/RawExtension cần xử lý phù hợp. [Disable Kubectl Validation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#disable-kubectl-validation)

Không diễn giải rộng thành “bỏ mọi schema trên cluster”. Kubernetes vẫn có các yêu cầu bắt buộc về kiểu dữ liệu, tên, trạng thái cập nhật và admission.

Cũng không khẳng định nó luôn chỉ tác động client-side validation trong mọi phiên bản. Kubectl mới có khả năng gửi lựa chọn field validation tới server; cách thực thi phụ thuộc phiên bản công cụ được tích hợp và server đích.

Trong mã xử lý hiện tại của Argo CD, validation là một đầu vào cho thao tác apply/create và được tính từ cấu hình chung cùng annotation target. Các nhánh phương thức khác cần được kiểm tra riêng. [Mã xử lý validation của resource operations](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/utils/kube/resource_ops.go)

## 3. Phân biệt strict, warn và ignore

Kubernetes có cơ chế field validation cho trường không được nhận diện hoặc trường trùng lặp trong request. Các mức thường gặp:

| Mức | Cách hiểu với unknown/duplicate fields |
| --- | --- |
| Strict | Từ chối request khi phát hiện các trường tương ứng |
| Warn | Có thể chấp nhận nhưng gửi cảnh báo |
| Ignore | Có thể bỏ qua các trường đó mà không cảnh báo |

Kubectl hiện chấp nhận `--validate=true` như strict và `--validate=false` như ignore. Ở các phiên bản cũ, cờ này có lịch sử gắn với kiểm tra cục bộ; không dùng cách mô tả cũ để suy ra toàn bộ hành vi hiện tại. [Kubernetes API Concepts: Field Validation](https://kubernetes.io/docs/reference/using-api/api-concepts/#validation-for-unrecognized-or-duplicate-fields)

Điều quan trọng là “chấp nhận request” không đồng nghĩa “mọi trường đã được lưu”. Nếu manifest có `datta` thay vì `data`, chế độ ignore có thể bỏ phần gõ sai. Người vận hành thấy lệnh không lỗi nhưng ConfigMap thiếu nội dung mong muốn.

Sai kiểu của một trường đã biết lại là tình huống khác. API có thể từ chối, chẳng hạn gửi số vào chỗ bắt buộc chuỗi. Việc chọn ignore cho unknown fields không biến một giá trị sai kiểu thành hợp lệ.

## 4. Những điều option này không bỏ qua

| Lỗi hoặc điều kiện | Validate=false có phải cách giải quyết không? |
| --- | --- |
| YAML không parse được | Không; sửa nguồn hoặc template |
| Sai apiVersion/kind | Không tự cung cấp API còn thiếu |
| CRD chưa được cài | Không tự tạo CRD |
| Thiếu quyền create/patch/update | Không thay RBAC |
| Sai kiểu dữ liệu của trường bắt buộc | API vẫn có thể từ chối |
| Vi phạm trường immutable | Không cho phép sửa tùy ý |
| Admission policy từ chối | Không vô hiệu hóa policy |
| Quota không đủ | Không cấp thêm quota |
| Image không tải được | Không sửa runtime |
| Health check chưa có | Không tạo phép đánh giá sức khỏe |

Admission kiểm tra request theo chính sách cluster; nếu một thành phần admission từ chối, request không được chấp nhận chỉ nhờ client tắt validation. [Admission Control của Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)

Nếu lỗi thực sự là một rule của policy tổ chức, cần điều chỉnh manifest hoặc chính sách theo thẩm quyền phù hợp. Không dùng Validate=false như một cơ chế bỏ qua quy định ấy.

## 5. Đặt ngoại lệ ở resource đã xác minh

Ưu tiên annotation của resource cụ thể:

~~~yaml
apiVersion: example.platform.io/v1
kind: PayloadEnvelope
metadata:
  name: external-settings
  namespace: integration-lab
  annotations:
    argocd.argoproj.io/sync-options: Validate=false
spec:
  payload:
    providerOption: example
~~~

`PayloadEnvelope` là kind giả định để minh họa vị trí annotation. Nó không phải CRD được cung cấp trong bài và không thể apply nếu môi trường không có API tương ứng.

Ngoại lệ nên có hồ sơ:

| Mục | Nội dung cần biết |
| --- | --- |
| Resource | Group, version, kind, namespace và name |
| Lỗi đã tái hiện | Trường và thông báo nguyên gốc |
| Hợp đồng API | Schema/tài liệu controller cho phép dữ liệu gì |
| Phiên bản | Argo CD, công cụ liên quan, Kubernetes và CRD |
| Kết quả kiểm chứng | Server chấp nhận gì, thực lưu gì |
| Phạm vi | Vì sao chỉ resource này cần ngoại lệ |
| Cách thu hồi | Khi nào có thể bật kiểm tra lại |

Không biến một lỗi trên một custom resource thành cấu hình bỏ validation cho cả Application chứa nhiều Deployment, Service và Secret chưa được đánh giá.

## 6. Cấu hình cấp Application có phạm vi rộng hơn

Argo CD cũng có cấu hình sync options ở Application:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - Validate=false
~~~

Khi chọn phạm vi này, phải đánh giá toàn bộ resource trong Application và những resource có thể được thêm về sau. Một option rộng tồn tại lâu dài dễ làm lỗi typo mới không được phát hiện ở tầng vốn đang có ích.

Nếu mục tiêu chỉ là một CR, đặt tại resource thường dễ giải thích và thu hồi hơn. Đọc manifest render cuối để bảo đảm annotation nằm trên đúng object.

Không mặc định đặt `Validate=true` trên một resource sẽ phủ nhận mọi lựa chọn tắt ở cấp trên. Trong đường xử lý hiện tại, validation còn phụ thuộc giá trị chung; cách thu hồi rõ ràng là xóa ngoại lệ không cần thiết khỏi những cấp đang tắt nó.

Với Helm/Kustomize, nguồn annotation có thể là chart template, values hoặc patch. Sửa đúng nguồn đó thay vì chỉ edit object live rồi để lần sync tiếp theo ghi lại.

## 7. Phân biệt với SkipDryRunOnMissingResource

Hai option giải quyết vấn đề khác nhau:

| Option | Vấn đề được nhắm tới |
| --- | --- |
| `Validate=false` | Cách kiểm tra schema/field trong thao tác đồng bộ |
| `SkipDryRunOnMissingResource=true` | Dry-run gặp loại resource chưa có trong discovery tại thời điểm tương ứng |

Nếu CRD được áp dụng trong cùng lượt sync, Argo CD có xử lý để bỏ dry-run của custom resource tương ứng theo cơ chế được tài liệu mô tả. Nếu CRD được một controller khác tạo về sau, cần thiết kế phụ thuộc và thời điểm resource trở nên sẵn sàng. [Skip Dry Run for New Custom Resource Types](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#skip-dry-run-for-new-custom-resources-types)

Không thêm cả hai option theo thói quen khi gặp:

~~~text
the server could not find the requested resource
~~~

Trước hết kiểm tra apiVersion/kind, CRD đã tồn tại chưa, version có served không và discovery có đọc được không. Nếu API không tồn tại ở lúc apply thật, bỏ dry-run hay validation cũng không tạo ra endpoint để lưu resource.

Tương tự, lỗi OpenAPI không truy cập được có thể do kết nối, chứng thực hoặc phiên bản. Tắt kiểm tra mà không điều tra có thể che một vấn đề cần sửa.

## 8. Trường hợp dữ liệu mở và RawExtension

Một số API cho phép chứa cấu hình không có bộ trường cố định ở một nhánh cụ thể. Có thể gặp dữ liệu nhúng hoặc RawExtension. Cần đọc CRD/tài liệu API để biết chính xác nhánh nào mở và nhánh nào vẫn có schema.

Ví dụ schema khái niệm:

~~~yaml
type: object
properties:
  spec:
    type: object
    properties:
      payload:
        type: object
        x-kubernetes-preserve-unknown-fields: true
~~~

Đây là phần schema minh họa, không phải một CRD hoàn chỉnh. Nó thể hiện payload có cách xử lý unknown fields riêng trong hợp đồng API.

Việc API cho phép một vùng dữ liệu mở không tự chứng minh phải tắt validation. Với schema và công cụ tương thích, kiểm tra có thể hoạt động bình thường. Chỉ thêm ngoại lệ khi đã tái hiện sự không phù hợp giữa phép kiểm tra và dữ liệu mà API thực sự cho phép.

Đừng cố tình làm schema sai để tạo ra nhu cầu Validate=false. Nếu CRD có schema lỗi, sửa hoặc nâng cấp CRD/controller có thể là cách giải quyết đúng hơn.

Kubernetes có cơ chế pruning và preserve-unknown-fields theo từng nhánh schema. Unknown fields có thể bị loại nếu không được giữ theo hợp đồng. [CustomResourceDefinitions: Controlling Pruning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/#controlling-pruning)

## 9. Trường hợp server-side apply với manifest một phần

Tài liệu Argo CD đưa ra cách dùng server-side apply cho manifest một phần của object đã tồn tại, cùng Validate=false khi cần.

Ví dụ khái niệm:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shared-api
  namespace: validation-lab
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true,Validate=false
spec:
  replicas: 3
~~~

Đây không phải manifest đủ để tạo một Deployment mới từ đầu. Nó chỉ có ý nghĩa trong một quy trình đã thiết kế quản lý một phần object sống có sẵn, nơi các trường còn lại được cung cấp và duy trì đúng.

Cần kiểm chứng:

- Deployment đã tồn tại và có cấu hình đầy đủ.
- Ai sở hữu replicas và những trường còn lại trong managedFields.
- Field manager của lượt apply là gì.
- Những trường bị bỏ khỏi manifest có bị xóa do quyền sở hữu trước đó không.
- Client-side apply migration có tác động gì trong phiên bản đang chạy.
- Có HPA hay controller khác quản lý replicas không.

Không chuyển một manifest đầy đủ đang được cùng manager quản lý sang manifest chỉ còn replicas rồi mặc định các trường bị bỏ luôn được giữ. Server-side apply xét quyền sở hữu trường; lược bỏ trường có thể mang ý nghĩa thay đổi quản lý.

Bỏ schema check không giải quyết xung đột thiết kế đó. Cặp option này cần được thử trên mô hình ownership đúng với môi trường. [Server-Side Apply trong Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#server-side-apply)

## 10. Đọc manifest cuối thay vì chỉ file nguồn

Trước khi kết luận cần ngoại lệ, lấy manifest được Argo CD sinh:

~~~shell
argocd app manifests validation-lab --app-namespace argocd
argocd app get validation-lab --app-namespace argocd -o yaml
~~~

Nếu chọn một revision cụ thể, dùng cờ revision/source tương ứng để cùng đầu vào với operation đang điều tra.

Các lỗi thường bắt đầu từ render:

| Nguồn | Ví dụ |
| --- | --- |
| Helm values | Số bị xuất vào trường chuỗi vì template không quote |
| Kustomize patch | Ghi sai đường dẫn hoặc sai kiểu |
| Ghép nhiều nguồn | Một object bị nguồn sau thay thế |
| Plugin | Tạo apiVersion hoặc trường không phù hợp cluster |
| Template ApplicationSet | Đưa chuỗi template vào boolean/object không đúng cách |

Sửa đầu vào hoặc cách render thường tốt hơn tắt kiểm tra đầu ra. Nếu API yêu cầu chuỗi mà thông tin nguồn là số, template cần tạo chuỗi đúng; không yêu cầu API thay đổi kiểu chỉ vì values ban đầu là numeric.

Đừng đưa manifest chứa Secret hoặc thông tin nhạy cảm vào log công khai trong quá trình chẩn đoán. Lưu đúng phần phục vụ xác định lỗi.

## 11. Dùng server dry-run để kiểm chứng một giả thuyết

Một phép kiểm tra hữu ích là gửi manifest tới đúng API server ở chế độ server dry-run:

~~~shell
kubectl -n validation-lab apply --dry-run=server --validate=true -f candidate.yaml -o yaml
kubectl -n validation-lab apply --dry-run=server --validate=false -f candidate.yaml -o yaml
~~~

So sánh kết quả với cùng manifest, cluster và phương thức. Server dry-run đi qua các giai đoạn request tương ứng nhưng không lưu object theo cơ chế Kubernetes. [Kubernetes API Concepts: Dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run)

Dù vậy, một phép thử bằng kubectl cục bộ không tự chứng minh Argo CD có cùng:

- Phiên bản thư viện/công cụ.
- Service account và quyền.
- Field manager.
- Phương thức client/server-side apply.
- Các lựa chọn migration và sync.
- Nội dung manifest sau render.

Ghi lại các khác biệt khi dùng kết quả để điều tra. Nếu cần kết luận về Argo CD, phải kiểm chứng thêm operation trong môi trường lab tương ứng.

Không đồng nhất `argocd app sync --dry-run` với mọi chi tiết của `kubectl --dry-run=server`. Hai công cụ có đường xử lý riêng; đọc đúng semantics của phiên bản trước khi diễn giải.

## 12. Chuẩn bị bài lab ba kết quả khác nhau

Bài lab dùng namespace riêng `validation-lab` và ConfigMap. Namespace cần tồn tại trước khi thử server dry-run; dry-run của ConfigMap không tự tạo namespace đích.

Chuẩn bị các file thử ngoài thư mục nguồn mà Argo CD tự render:

~~~text
lab-fixtures/
  valid-configmap.yaml
  invalid-type.yaml
  unknown-field.yaml

apps/validation-lab/
  configmap.yaml
~~~

Không đưa file cố ý sai vào path ứng dụng ngoài bước thử đã định. Một directory source có thể đọc nhiều file YAML cùng lúc và làm kết quả không còn chỉ liên quan file đang nghiên cứu.

Ghi phiên bản:

~~~shell
argocd version
kubectl version -o yaml
kubectl apply --help
~~~

Giữ apply thông thường cho ca cơ bản, không thêm Replace, Force hoặc SkipDryRunOnMissingResource. Dùng một Application thủ công và không có CI khác gửi operation.

Mục tiêu:

| Ca | Điều cần chứng minh |
| --- | --- |
| Manifest hợp lệ | Có thể kiểm tra với validation bật |
| Sai kiểu trường đã biết | Tắt validation không bảo đảm request được chấp nhận |
| Sai tên trường | Ignore có thể làm request qua nhưng bỏ trường mong muốn |

## 13. Ca A: manifest hợp lệ không cần ngoại lệ

File `valid-configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-valid
  namespace: validation-lab
data:
  attempts: "5"
  mode: lab
~~~

Thực hiện:

~~~shell
kubectl apply --dry-run=server --validate=true -f ./lab-fixtures/valid-configmap.yaml -o yaml
~~~

Kết quả mong đợi là server chấp nhận request thử và trả object có data tương ứng. Những trường metadata hoặc default có thể được thêm theo cách API xử lý.

Ca này xác nhận đường kết nối/quyền/phương thức đủ cho phép kiểm tra cơ bản. Nếu nó thất bại, xử lý lỗi trước khi so sánh Validate=false; lỗi namespace hoặc quyền sẽ làm mọi kết luận về schema thiếu cơ sở.

Không cần thêm Validate=false vào manifest hợp lệ chỉ vì một resource khác trong dự án từng cần ngoại lệ.

## 14. Ca B: sai kiểu vẫn bị từ chối

File `invalid-type.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-invalid-type
  namespace: validation-lab
data:
  attempts: 5
~~~

`ConfigMap.data` yêu cầu giá trị chuỗi. Ở file này, `5` là số trong YAML, khác với `"5"`.

Thử:

~~~shell
kubectl apply --dry-run=server --validate=false -f ./lab-fixtures/invalid-type.yaml -o yaml
~~~

Kỳ vọng không được chấp nhận như một ConfigMap hợp lệ chỉ nhờ --validate=false. Đọc thông báo thực tế; cách báo lỗi có thể khác theo phiên bản và tầng giải mã/validation.

Ghi lại:

- Exit code.
- Trường bị báo lỗi.
- Thông báo cho thấy lỗi giải mã/kiểu dữ liệu hay lỗi khác.
- Có object thử nào được lưu không.

Server dry-run không lưu object. Nếu tên này đã tồn tại từ một lượt khác, phân biệt nó với đối tượng của lượt thử hiện tại thay vì dùng sự tồn tại của tên làm kết luận.

Cách sửa là chuyển giá trị thành chuỗi theo ý nghĩa API và kiểm tra lại với validation bật. Không thêm force, replace hoặc ignore toàn bộ diff để che trường sai.

## 15. Ca C: unknown field có thể bị bỏ âm thầm

File `unknown-field.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-unknown-field
  namespace: validation-lab
datta:
  expected: present
~~~

`datta` là lỗi cố ý; trường đúng là `data`.

Thử strict:

~~~shell
kubectl apply --dry-run=server --validate=true -f ./lab-fixtures/unknown-field.yaml -o yaml
~~~

Ở môi trường hỗ trợ strict field validation tương ứng, kỳ vọng nhận lỗi unknown field.

Thử ignore:

~~~shell
kubectl apply --dry-run=server --validate=false -f ./lab-fixtures/unknown-field.yaml -o yaml
~~~

Request có thể được chấp nhận nhưng không có dữ liệu ConfigMap như ý định. Phải đọc object trả về, đặc biệt `data` và trường gõ sai. Một annotation chứa bản ghi input không đồng nghĩa API đã lưu `datta` thành một trường có hiệu lực.

Có thể đọc kết quả có cấu trúc trong PowerShell:

~~~powershell
$previewRaw = kubectl apply --dry-run=server --validate=false -f ./lab-fixtures/unknown-field.yaml -o json
$previewExitCode = $LASTEXITCODE

if ($previewExitCode -ne 0) {
    throw "Phep thu ignore khong thanh cong. Ma: $previewExitCode"
}

$preview = ($previewRaw -join [Environment]::NewLine) | ConvertFrom-Json
Write-Output "Object: $($preview.kind)/$($preview.metadata.name)"
Write-Output 'Data ma API tra ve:'
$preview.data | ConvertTo-Json -Depth 10
~~~

Kết quả thành công ở ca này minh họa điều bị mất khi bỏ strict check. Nó không phải lý do chấp nhận typo trong manifest thật.

Sửa `datta` thành `data` và chạy lại strict. Mục tiêu cuối là manifest đúng, không phải có exit code 0 bằng mọi cách.

## 16. Kiểm chứng annotation trong Argo CD lab

Trong path `apps/validation-lab`, baseline hợp lệ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-marker
  namespace: validation-lab
data:
  attempts: "5"
  release: A
~~~

Đồng bộ baseline bằng Application đã cấu hình đúng nguồn và đích. Xác nhận live data trước khi tạo ca sai.

Sau đó, trong một revision lab riêng, thêm annotation và cố ý đổi attempts thành số:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-marker
  namespace: validation-lab
  annotations:
    argocd.argoproj.io/sync-options: Validate=false
data:
  attempts: 6
  release: B
~~~

Xem manifest render và thực hiện sync thật trong lab:

~~~shell
argocd app manifests validation-lab --app-namespace argocd
argocd app sync validation-lab --app-namespace argocd --prune=false --dry-run=false
argocd app get validation-lab --app-namespace argocd --show-operation -o yaml
kubectl -n validation-lab get configmap validation-marker -o yaml
~~~

Kiểm tra mã thoát từng lệnh. Kỳ vọng dữ liệu sai kiểu không trở thành ConfigMap hợp lệ chỉ vì annotation. Nếu Argo CD chặn ở bước so sánh/render trước apply, ghi đúng tầng đó; không nói API đã nhận request khi chưa có bằng chứng.

Phép thử server dry-run ở phần trước giúp xác định hợp đồng API, còn ca Argo CD xác định hành vi đường đồng bộ của bản cài đặt.

Không suy ra mọi resource khác được rollback nếu operation này thất bại. Sync nhiều object không phải giao dịch nguyên tử; đọc từng resource chịu tác động.

## 17. Sửa lỗi và thu hồi ngoại lệ không cần thiết

Sửa nguồn thành:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-marker
  namespace: validation-lab
data:
  attempts: "6"
  release: B
~~~

Không giữ Validate=false vì ConfigMap này không có lý do ngoại lệ đã xác minh. Commit/push bản sửa, đọc manifest và sync với cấu hình validation bình thường.

Kiểm chứng:

- Application không còn Validate=false cấp rộng.
- Manifest resource không còn annotation tắt validation.
- Operation dùng đúng revision đã sửa.
- Live data có attempts là chuỗi và release B.
- Không còn lỗi bị che bằng ignore rule khác.

Nếu key sync-options còn những lựa chọn hợp lệ khác, chỉ bỏ phần Validate=false và giữ phần còn có chủ đích. Không xóa cả key mà không đọc nội dung.

Với một ngoại lệ thật cho CR, giữ nó tới khi đã sửa nguyên nhân hoặc xác minh bản công cụ/schema mới xử lý được. Sau đó thu hồi bằng một thay đổi có bằng chứng, không dựa riêng vào việc một operation gần đây Succeeded.

## 18. Kiểm chứng ngoại lệ dương cho API thật

Nếu nhóm có một resource thực sự cần Validate=false, xây ca kiểm chứng bằng hợp đồng của API đó:

1. Lấy manifest tối thiểu nhưng đủ ý nghĩa, không chứa dữ liệu nhạy cảm.
2. Ghi phiên bản CRD/controller cùng schema hiện hành.
3. Tái hiện lỗi khi kiểm tra bình thường.
4. Xác định lỗi nằm ở phép kiểm tra cần bỏ, không phải API không chấp nhận object.
5. Thử đường API phù hợp, đọc object trả về để biết trường có được giữ.
6. Thực hiện operation Argo CD trong môi trường thử nghiệm.
7. Đọc lại object sống cùng status controller.
8. Kiểm thử hành vi mà dữ liệu đó được kỳ vọng tạo ra.
9. Giới hạn annotation vào resource đã kiểm chứng.

Không có một CRD thật như vậy thì không cần cài một sản phẩm cũ chỉ để tạo lỗi RawExtension giống một ví dụ lịch sử. Ba ca lab đã đủ để hiểu giới hạn; ca dương thực tế phải dựa trên API đang được sử dụng.

Một ngoại lệ được chấp nhận cần chứng minh cả “kiểm tra mặc định đang không phù hợp” lẫn “dữ liệu vẫn hợp lệ và được API/controller hiểu đúng”. Chỉ một trong hai chưa đủ.

## 19. Bổ sung kiểm tra đúng với ngoại lệ

Khi bỏ một lớp kiểm tra không phù hợp, vẫn cần giữ những kiểm tra có giá trị:

| Đối tượng kiểm tra | Cách đánh giá |
| --- | --- |
| YAML/JSON render | Parse được, đúng danh tính và đầu vào |
| Schema CRD thực tế | Version phục vụ đúng, nhánh mở/đóng được hiểu |
| Dữ liệu bắt buộc | Fixture hoặc kiểm tra theo hợp đồng API |
| API server | Dry-run phù hợp, admission và validation |
| Object sau lưu | Trường cần thiết còn tồn tại, không bị prune |
| Controller | Conditions/status và log phản ánh xử lý đúng |
| Hành vi ứng dụng | Kiểm thử kết quả thực tế khi cần |

Không viết một bộ kiểm tra chỉ xác nhận annotation có đúng chuỗi Validate=false. Điều quan trọng là dữ liệu nào được chấp nhận, dữ liệu sai nào vẫn bị phát hiện và trạng thái sau cùng có ý nghĩa gì.

Nếu dùng schema validator trong CI, chọn schema đúng phiên bản và cấu hình phạm vi mở đúng API. Một bộ schema cũ có thể tạo false positive; một cấu hình bỏ qua toàn bộ CR cũng có thể bỏ sót lỗi thật. Ghi nhận lựa chọn để người xem thay đổi hiểu được độ bao phủ.

## 20. Chẩn đoán khi ngoại lệ không cho kết quả mong muốn

| Hiện tượng | Kiểm tra tiếp |
| --- | --- |
| Annotation có nhưng vẫn lỗi YAML | Lỗi xảy ra trước bước validation của sync |
| Báo kind/resource không tồn tại | CRD, served version, discovery và thứ tự phụ thuộc |
| Vẫn lỗi sai kiểu | Hợp đồng trường của API, không phải chỉ unknown fields |
| Admission vẫn từ chối | Rule và tài liệu policy tương ứng |
| Lệnh thành công nhưng field mất | Unknown field/pruning, typo hoặc schema không giữ nhánh đó |
| SSA partial xóa hoặc thiếu trường | Field ownership, manager, migration và object trước apply |
| Chỉ một file đúng nhưng Argo CD vẫn lỗi | Manifest render cuối và các nguồn khác |
| Gỡ annotation nhưng validation vẫn tắt | Option cấp Application/operation còn hiệu lực |
| Apply qua kubectl được, Argo CD không | Quyền, phiên bản, manager, cách render và phương thức khác |
| Sync thành công nhưng controller không xử lý | Status, hợp đồng CR và dữ liệu thực được lưu |

Không bật đồng thời Validate=false, SkipDryRunOnMissingResource, Force và Replace chỉ để làm mất thông báo. Mỗi lựa chọn cần lý do riêng; thay nhiều cơ chế cùng lúc làm khó xác định điều gì thực sự được sửa.

Khi chưa xác định tầng lỗi, giữ thông báo nguyên gốc và giảm manifest tới ca tái hiện nhỏ. Sửa nguyên nhân cụ thể giúp giới hạn ngoại lệ rõ hơn một Application-wide switch.

## 21. Tiêu chí hoàn thành

Sau bài học, cần có:

- Sơ đồ hoặc mô tả các tầng kiểm tra và vị trí ngoại lệ tác động.
- Kết quả ca manifest hợp lệ với validation bật.
- Kết quả ca sai kiểu dù đã chọn false.
- Kết quả ca unknown field cùng object server trả về.
- Bằng chứng annotation chỉ áp dụng cho phạm vi đã chọn trong Argo CD.
- Bản sửa manifest và việc thu hồi ngoại lệ không cần thiết.
- Hồ sơ hợp đồng API nếu vẫn phải giữ một ngoại lệ thực tế.

Tự kiểm tra bằng các câu hỏi: “Lỗi nào đang được bỏ qua?”, “API có thực lưu trường mình muốn không?”, “Nếu resource được tạo mới thay vì cập nhật thì manifest còn đủ không?” và “Tầng nào vẫn có quyền từ chối request?”.

Bạn đã dùng Validate=false phù hợp khi chỉ ra được lý do, phạm vi, kiểm chứng dương/âm và cách thu hồi. Thành công của một lệnh là dữ liệu để phân tích; object cùng hành vi controller mới cho biết cấu hình có đạt ý định hay chưa.
