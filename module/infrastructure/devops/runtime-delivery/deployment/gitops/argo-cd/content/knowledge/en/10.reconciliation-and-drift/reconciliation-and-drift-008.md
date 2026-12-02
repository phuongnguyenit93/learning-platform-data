# Áp dụng resource exclusions hoặc inclusions theo nhu cầu theo dõi

## Mục tiêu bài học

Sau bài này, bạn có thể chọn phạm vi tài nguyên Argo CD cần khám phá/theo dõi, đọc đúng cấu hình resource exclusions và inclusions, rồi đánh giá ảnh hưởng tới sync và quan sát. Bạn cũng sẽ phân biệt bộ lọc loại tài nguyên với ignore field, quyền truy cập và chính sách xóa.

Bài thuộc chương **Đối chiếu và sai lệch** của module `DEVOPS_ARGO_CD`. Các cấu hình trong bài là ví dụ thiết kế ở cấp một cài đặt Argo CD; cần kiểm tra phạm vi thực tế trước khi đưa vào hệ thống dùng chung.

## 1. Theo dõi tài nguyên có phạm vi và chi phí

Để đối soát ứng dụng, Argo CD cần biết những loại tài nguyên Kubernetes liên quan và quan sát trạng thái live. Một cluster có thể có nhiều đối tượng do controller/operator sinh ra, trong đó một số loại có số lượng lớn hoặc thay đổi thường xuyên.

```mermaid
flowchart TD
    A[Kubernetes API: các loại tài nguyên] --> F[Bộ lọc inclusion/exclusion]
    F --> C[Phạm vi Argo CD khám phá và theo dõi]
    C --> R[Đối soát và sync theo cấu hình]
    O[Những loại ngoài phạm vi] --> X[Cần cơ chế quản lý/quan sát khác phù hợp]
```

Nếu một loại tài nguyên không cần Argo CD quản lý, loại nó khỏi phạm vi có thể giảm tải theo dõi và độ nhiễu. Nhưng đổi phạm vi cũng làm giảm những gì hệ thống có thể quan sát/quản lý; đây là một quyết định vận hành.

Tài liệu Argo CD mô tả exclusions/inclusions tác động tới discovery và sync, không chỉ ẩn một dòng trong giao diện. [Resource Exclusion/Inclusion](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#resource-exclusioninclusion).

## 2. Chọn đúng cơ chế cho câu hỏi đang cần giải quyết

| Nhu cầu | Cơ chế cần đánh giá |
| --- | --- |
| Một field do HPA/webhook/controller khác quản lý | ignoreDifferences có phạm vi hẹp |
| Một loại tài nguyên không cần Argo CD khám phá/sync | resource.exclusions |
| Cài đặt Argo CD chỉ quản lý một tập loại tài nguyên được xác định | resource.inclusions |
| Giảm reconcile do một số update thường xuyên | Cấu hình tối ưu reconcile phù hợp |
| Hạn chế identity được đọc/ghi gì | Kubernetes RBAC và cấu hình quyền liên quan |
| Hạn chế Application được triển khai loại tài nguyên nào | AppProject cùng quyền cluster |
| Giữ hoặc xóa tài nguyên ngoài desired | Chính sách prune/deletion và ownership |

Ví dụ, một Deployment có replicas do HPA điều khiển nhưng image vẫn cần GitOps quản lý. Loại toàn bộ Deployment khỏi discovery/sync để tránh diff replicas sẽ rộng hơn ý định rất nhiều.

Ngược lại, ignore một field của hàng nghìn đối tượng không nhất thiết làm giảm chi phí list/watch cả loại tài nguyên đó. Cần chọn cơ chế theo mục tiêu đã đo và phạm vi cần quản lý.

## 3. resource.exclusions nằm trong cấu hình hệ thống

Các rule được khai báo trong `data` của ConfigMap cấu hình Argo CD, thường là argocd-cm ở namespace cài đặt.

Ví dụ minh họa một loại bản ghi tạm do controller CI quản lý:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  resource.exclusions: |
    - apiGroups:
        - ci.example.com
      kinds:
        - RunRecord
      clusters:
        - https://lab-api.example.com:6443
```

`ci.example.com/RunRecord` và URL là giả định để học cách match, không phải CRD hoặc cluster đã tồn tại. Rule chỉ có tác động phù hợp khi tên group, kind và địa chỉ cluster thật khớp.

Đây là phần cấu hình cần hợp nhất vào nguồn sở hữu argocd-cm. Không áp dụng nguyên ConfigMap tối thiểu lên một cài đặt có nhiều key/rule đang vận hành. Nếu Helm, Operator hoặc Git quản lý cấu hình, sửa tại nơi sở hữu đúng thay vì thay live rồi để lần đối soát sau ghi lại.

## 4. Mỗi rule match API group, kind và cluster URL

| Field | Dữ liệu dùng để match | Ví dụ |
| --- | --- | --- |
| apiGroups | API group, không gồm version | apps, batch, ci.example.com |
| kinds | Kind của đối tượng | Deployment, Job, RunRecord |
| clusters | URL cluster mà Argo CD sử dụng | https://lab-api.example.com:6443 |

Ba chiều cùng khớp thì rule áp dụng. Các danh sách chứa những pattern được chấp nhận; nhiều rule mở rộng các trường hợp có thể match. Cấu hình hỗ trợ glob, chẳng hạn `"*"`.

Những điểm dễ nhầm:

- Group apps không phải apiVersion apps/v1.
- Kind Deployment khác tên resource số nhiều deployments trong một số lệnh kubectl.
- clusters match URL, không tự match kubeconfig context, tên Application hoặc tên cluster hiển thị.
- Exclusions/inclusions ở đây không có điều kiện name hoặc namespace để chọn riêng một đối tượng.

Tài liệu ví dụ argocd-cm nêu bỏ một chiều group/kind/cluster có thể làm chiều đó match mọi giá trị. Vì vậy, khai báo đầy đủ các chiều khi cần phạm vi hẹp và review kỹ mọi wildcard. [argocd-cm configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

## 5. Core API group và glob phải được viết đúng YAML

Với ConfigMap, Secret hoặc Pod ở core API group, group được biểu diễn bằng chuỗi rỗng:

```yaml
- apiGroups:
    - ""
  kinds:
    - ConfigMap
  clusters:
    - https://lab-api.example.com:6443
```

Với wildcard, quote dấu sao:

```yaml
- apiGroups:
    - ci.example.com
  kinds:
    - "*"
  clusters:
    - https://lab-api.example.com:6443
```

Ví dụ thứ hai rộng hơn: nó chọn mọi kind thuộc group CI ở cluster đó. Đừng dùng `"*"` khi chỉ một kind gây vấn đề mà chưa xem những loại khác trong group.

ConfigMap data chứa một chuỗi YAML qua block `|`. Có hai lớp cần đúng: YAML của ConfigMap và YAML danh sách rule bên trong chuỗi. Một file YAML ngoài hợp lệ chưa tự chứng minh controller đọc được cấu trúc rule bên trong.

Tên URL cũng cần khớp địa chỉ thật đã đăng ký. Sự khác nhau về endpoint, scheme hoặc port có thể làm một rule không match như người viết dự định.

## 6. resource.inclusions là allow-list cho phạm vi của cài đặt

Khi không giới hạn bằng inclusions, các group/kind thường nằm trong phạm vi bao gồm theo mặc định, sau khi xét những exclusions có hiệu lực. Khi chủ động khai báo inclusions, bạn đang xác định tập được chọn.

Ví dụ một cài đặt lab chỉ cần một số loại trên một cluster:

```yaml
data:
  resource.inclusions: |
    - apiGroups:
        - apps
      kinds:
        - Deployment
        - ReplicaSet
      clusters:
        - https://lab-api.example.com:6443
    - apiGroups:
        - ""
      kinds:
        - Pod
        - Service
        - ConfigMap
      clusters:
        - https://lab-api.example.com:6443
```

Ví dụ chưa phải một allow-list hoàn chỉnh cho mọi ứng dụng. Nó không gồm Namespace, Secret, PVC, StatefulSet, Job, RBAC hoặc custom resource. Nếu các Application cần những loại đó, chúng sẽ cần được đánh giá và bổ sung phù hợp.

Đặc biệt, các cluster không khớp bất kỳ inclusion nào cũng không tự giữ phạm vi cũ. Một rule chỉ nói tới lab trong một Argo CD quản lý nhiều cluster có thể ảnh hưởng cả những cluster không được nhắc tên.

Do đó, inclusions là lựa chọn phù hợp khi có danh mục được quản lý rõ, không phải cách thêm một ngoại lệ nhỏ mà bỏ qua các loại/cluster còn lại.

## 7. Exclusions được trừ khỏi tập inclusions

Có thể hình dung logic cấu hình:

```text
Tập được chọn bởi inclusions
       − các loại match exclusions
       = phạm vi còn được cấu hình để theo dõi/quản lý
```

Quy tắc này vẫn chịu các điều kiện hệ thống như discovery API, quyền và những loại bị loại theo mặc định/phiên bản. Inclusion không ép Argo CD đọc hoặc sync thứ nó không có quyền hay không hỗ trợ. [Quan hệ inclusions và exclusions](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#resource-exclusioninclusion).

Một bảng kiểm tra giả định:

| Resource ở cluster lab | Inclusion match | Exclusion match | Kết quả theo hai danh sách |
| --- | --- | --- | --- |
| apps/Deployment | Có | Không | Còn trong phạm vi |
| core/ConfigMap | Có | Có | Bị loại |
| batch/Job | Không | Không | Không được chọn |
| ci.example.com/RunRecord | Có | Có | Bị loại |

Không dùng một inclusion mới để khẳng định đã bật lại loại vẫn còn match exclusion. Khi có nhiều pattern, liệt kê những rule cùng match để hiểu kết quả thay vì chỉ đọc dòng cuối file.

## 8. Phân biệt bộ lọc theo loại với quyền truy cập

Exclusion không tự thu hồi quyền Kubernetes của identity Argo CD. Nếu credential vẫn được cấp quyền đọc/ghi, đổi bộ lọc trong cấu hình không thay Role/ClusterRole hoặc binding tương ứng.

Inclusion cũng không tự cấp quyền. Một loại nằm trong danh sách nhưng identity không có list/watch/apply cần thiết vẫn có thể gặp giới hạn theo cơ chế hệ thống.

Khi mục tiêu là giới hạn quyền, cấu hình RBAC thực tế và phạm vi cluster/project phải là phần thiết kế. Argo CD có thêm khả năng respectRBAC để điều chỉnh hành vi theo quyền discovery trong những phiên bản/cấu hình hỗ trợ; nó cần được đánh giá riêng, không suy từ một rule exclusion. [Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#cluster-rbac).

Tương tự, AppProject giới hạn ý định triển khai của Application không thay thế quyền API server. Một nhóm tài nguyên có thể được project cho phép nhưng bị bộ lọc hệ thống loại, hoặc được discovery nhưng project không cho Application triển khai.

## 9. Loại khỏi theo dõi không phải xóa hoặc bàn giao tự động

Khi thêm exclusion cho một loại đã có live resource, đối tượng Kubernetes không tự biến mất chỉ vì Argo CD không còn theo dõi nó. Cũng không có một controller khác tự nhận trách nhiệm chỉ nhờ rule đó.

Cần trả lời trước khi thay phạm vi:

- Ai quản lý các đối tượng sau khi bị loại?
- Argo CD còn nguồn manifest muốn tạo loại đó không?
- Lỗi/warning excluded resource sẽ được quan sát ra sao?
- Ai kiểm tra health, dung lượng, retention và sự cố của loại bị loại?
- Nếu bỏ exclusion sau này, desired hiện tại sẽ tác động thế nào?

Không dùng exclusion làm bảo đảm giữ tài nguyên khỏi mọi thao tác xóa. Đây không phải cam kết retention trước việc xóa namespace, controller khác, công cụ ngoài hoặc thay đổi cấu hình tương lai.

Nếu mục tiêu chỉ là không prune một resource được quản lý, đánh giá policy vòng đời đúng lớp. Nếu mục tiêu giao hoàn toàn một loại cho operator, cần phân công và kiểm chứng operator đó hoạt động.

## 10. Nguồn render và phạm vi quản lý là hai lớp khác nhau

Một Helm chart hoặc Kustomization có thể vẫn sinh resource bị exclusion. Thêm rule không tự chỉnh chart, xóa template hay thay nội dung artifact trong Git.

```text
Chart/Kustomize sinh RunRecord
        → manifest nguồn có đối tượng
        → bộ lọc quản lý loại RunRecord
        → đối tượng bị loại khỏi discovery/sync theo cấu hình
```

Do đó, xem manifest có resource chưa chứng minh Argo CD sẽ quản lý/sync nó. Ngược lại, không thấy resource trong cây ứng dụng chưa chứng minh API server không có đối tượng đó.

Nếu một Application cần loại resource để vận hành nhưng cấu hình hệ thống loại nó, phải sửa thiết kế nguồn/phạm vi phù hợp. Đừng chấp nhận một warning excluded rồi báo triển khai đầy đủ chỉ vì những tài nguyên khác đã sync.

Tài nguyên do workload/operator sinh động cũng khác với tài nguyên được khai báo trực tiếp trong source. Phân loại vai trò trước khi quyết định loại cả kind khỏi hệ thống.

## 11. Đọc cấu hình và API inventory trước khi viết rule

Các lệnh đọc minh họa, thay context và namespace theo môi trường thật:

```bash
kubectl --context management-cluster -n argocd get configmap argocd-cm -o yaml
argocd cluster list
kubectl --context lab-cluster api-resources
```

Dùng cấu hình cluster thực tế để xác nhận URL Argo CD sử dụng; không lấy tên kubeconfig context làm pattern clusters. `api-resources` giúp nhận biết group, kind và phạm vi namespaced, nhưng không tự đo số lượng hoặc chi phí list/watch của loại đó.

Để đánh giá một loại có nhiều đối tượng, thu thập số lượng, tốc độ thay đổi và tác động controller/API server bằng công cụ quan sát được cấp quyền. Không loại một API group lớn chỉ dựa vào vài lần thấy UI tải chậm.

Đọc cả rule đang có và nguồn cài đặt/phiên bản. Một số loại được loại theo mặc định hoặc qua cấu hình bundled; ghi một chuỗi resource.exclusions mới có thể thay toàn bộ giá trị cũ nếu không hợp nhất đúng.

## 12. Chuẩn bị thay đổi cấu hình có thể review

Một phương án cụ thể nên chứa:

```text
Loại tài nguyên và cluster URL cần chọn/loại
Lý do và dữ liệu quan sát trước thay đổi
Những Application/source có liên quan
Danh sách rule trước và sau, giữ rõ các mặc định cần giữ
Bên tiếp tục quản lý/quan sát tài nguyên bị loại
Tiêu chí kiểm tra và cách khôi phục phạm vi
```

Sửa ở nơi sở hữu argocd-cm, như values của chart cài Argo CD, tài nguyên do Operator quản lý hoặc repository self-management. Review kết quả render của cấu hình cài đặt để biết giá trị cuối cùng, không chỉ đoạn values vừa thêm.

Không có một bước restart bắt buộc chung cho mọi phiên bản/cách cài trong bài này. Đối chiếu cơ chế nạp cấu hình, cache và yêu cầu rollout của hệ thống thực tế, rồi kiểm tra bằng trạng thái/log. Không coi việc ConfigMap đã ghi thành công là bằng chứng controller đã dùng đúng phạm vi mới.

Đặc biệt, nếu Argo CD tự quản lý cấu hình của nó, không loại nhầm ConfigMap hoặc loại tài nguyên cần cho chính vòng self-management mà chưa có kế hoạch riêng.

## 13. Bài thực hành lập bảng match mà chưa đổi hệ thống dùng chung

Giả định một cài đặt thử nghiệm chỉ quản lý cluster lab và có các nhu cầu:

| Loại | Nguồn tạo | Argo CD có cần quản lý? |
| --- | --- | --- |
| apps/Deployment | Git của ứng dụng | Có |
| core/Service | Git của ứng dụng | Có |
| core/ConfigMap | Git của ứng dụng | Có |
| ci.example.com/RunRecord | Controller CI tạo tạm | Không trong thiết kế giả định |
| ci.example.com/Pipeline | Git của nền tảng | Có |

Đề xuất exclusion chỉ cho RunRecord tại URL lab. Dùng rule ở phần 3, thay URL/group/kind theo inventory thật nếu thực hành trên hệ thống có API tương ứng.

Hãy chứng minh bằng bảng match rằng Pipeline cùng group không bị loại, Deployment vẫn nằm trong phạm vi và rule không áp dụng cho URL cluster khác.

Tiếp theo, thử thay kinds thành `"*"` trong bản nháp và dự đoán: Pipeline cũng bị chọn bởi exclusion. Không cần áp dụng thay đổi rộng đó để thấy lỗi thiết kế.

Bài không yêu cầu cài CRD giả hoặc loại ConfigMap khỏi một Argo CD dùng chung. Mục tiêu trước tiên là kiểm tra logic match và phạm vi thay đổi cụ thể.

## 14. Kiểm chứng khi áp dụng trong môi trường thử nghiệm được chuẩn bị

Nếu có một instance/cluster thử nghiệm phù hợp và quyết định cấu hình đã được chấp thuận theo quy trình, áp dụng qua nguồn sở hữu rồi kiểm tra:

1. Giá trị argocd-cm cuối cùng chứa đúng rule, cấu trúc YAML hợp lệ và không làm mất rule cần giữ.
2. Controller đã nạp cấu hình theo cơ chế phiên bản đang dùng, không có lỗi parsing/cache liên quan.
3. Loại cần loại không còn nằm trong hành vi discovery/sync mong đợi của Argo CD.
4. Loại kiểm soát như Deployment/Service hoặc Pipeline vẫn được quan sát và quản lý đúng.
5. Đối tượng bị loại vẫn được kiểm tra qua API/cơ chế quản lý khác thích hợp.
6. Số liệu theo dõi liên quan đáp ứng mục tiêu, không chỉ giao diện bớt tài nguyên.

Ví dụ quan sát đối tượng thật ngoài cây Argo CD, nếu API giả định đã có trong lab:

```bash
kubectl --context lab-cluster get runrecords.ci.example.com -A
```

Chỉ dùng lệnh khi group/resource thực tế tồn tại và quyền cho phép; tên resource số nhiều cần đối chiếu inventory. Không có RunRecord trong API sẽ là điều kiện khác với RunRecord có thật nhưng bị Argo CD loại.

Khi khôi phục rule cũ, xem xét cả desired và automated policy trước khi đưa loại trở lại phạm vi. Những thay đổi tích lũy trong thời gian bị loại có thể tạo diff cần review.

## 15. Giới hạn bộ lọc và cách chẩn đoán

| Dấu hiệu/nhu cầu | Kiểm tra hoặc lựa chọn phù hợp |
| --- | --- |
| Rule không match | API group không gồm version, kind chính xác và cluster URL |
| Nhiều Application mất loại resource | Phạm vi hệ thống, wildcard và inclusion còn thiếu |
| Chỉ muốn bỏ một namespace/name | Exclusions/inclusions theo loại không diễn đạt phạm vi đó |
| Muốn bỏ một field controller quản lý | ignoreDifferences hẹp và policy sync thích hợp |
| Muốn giảm sự kiện reconcile của status | Cơ chế ignore resource updates theo mục tiêu |
| Resource bị loại vẫn tồn tại | Đó không phải thao tác xóa hoặc chuyển quyền tự động |
| Inclusion không bật lại resource | Kiểm tra exclusions, quyền, mặc định và API discovery |
| Nguồn sinh resource nhưng không sync | Xem warning/filter hệ thống và thiết kế phạm vi |

Ở phiên bản hỗ trợ, resource.selectors có thể lọc những đối tượng được list/watch theo label selector; đây là cơ chế riêng với những điều kiện/giới hạn cần đọc trước khi áp dụng. Không thêm field namespace hoặc name tự nghĩ ra vào exclusions rồi giả định controller hiểu. [Filtering resources with a label selector](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#filtering-resources-with-a-label-selector).

Cũng phân biệt bỏ một số resource updates để tối ưu reconcile với loại cả group/kind. Hai cách có tác động quan sát và quản lý khác nhau. [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

## 16. Tự kiểm tra

Một Argo CD quản lý lab và production. Để giảm nhiễu từ bản ghi CI, người vận hành định đặt inclusions chỉ có Deployment của URL lab, rồi exclusions mọi kind trong group CI. Trong group CI còn có Pipeline do Git quản lý. Họ cho rằng resource biến mất khỏi UI nghĩa là đã được xóa và quyền đọc cũng bị thu hồi.

Hãy sửa thiết kế:

1. Inclusion trên ảnh hưởng các loại và cluster không khớp như thế nào?
2. Exclusion nên giới hạn kind/cluster ra sao để giữ Pipeline cần quản lý?
3. Vì sao UI không hiển thị không chứng minh resource đã bị xóa?
4. Cần cấu hình gì riêng để thay quyền Kubernetes?
5. Cần kiểm chứng loại được loại và loại kiểm soát nào trước/sau thay đổi?

Hoàn thành bài khi bạn giải thích được **loại tài nguyên nào ở cluster nào được theo dõi, vì sao chọn phạm vi đó và ai chịu trách nhiệm cho phần bị loại**. Bộ lọc khi đó phục vụ thiết kế quản lý và hiệu năng có bằng chứng, thay vì chỉ che một phần trạng thái hệ thống.