# Quản lý tên, nhãn và danh mục cluster

Khi Argo CD quản lý nhiều cluster, tên dễ đọc giúp con người chọn đúng đích; nhãn giúp hệ thống chọn đúng tập cluster; danh mục giúp biết cluster thuộc ai, đang ở vòng đời nào và có được phép nhận ứng dụng hay không. Nếu ba phần này không thống nhất, một thay đổi metadata có thể khiến ApplicationSet thêm hoặc bỏ hàng loạt Application.

Trong module **DEVOPS_ARGO_CD**, quản lý danh mục cluster là một phần của phân phối Kubernetes theo GitOps. Git lưu quy ước và trạng thái mong muốn; cluster registration cung cấp kết nối; ApplicationSet chọn cluster theo metadata; AppProject và Kubernetes RBAC tiếp tục giới hạn quyền triển khai. Nhãn không tự thay thế bất kỳ lớp phân quyền nào trong chuỗi đó.

Bài học thiết kế danh mục có ID ổn định, quy ước tên, bộ nhãn nhỏ và quy trình thay đổi có thể kiểm chứng. Lab dùng hai cluster đã đăng ký trong Argo CD, chỉ tự sinh Application trước rồi mới sync một ConfigMap nhỏ. Các tên, domain và địa chỉ trong ví dụ đều là dữ liệu minh họa cần thay khi thực hành.

## 1. Phân biệt các loại tên trước khi xây danh mục

Một cluster có thể đồng thời mang nhiều tên. Chúng không tự đồng bộ với nhau và phục vụ những mục đích khác nhau.

| Định danh | Ví dụ | Được dùng ở đâu |
|---|---|---|
| Tên cluster tại nhà cung cấp/hạ tầng | `eks-payments-dev-01` | Hệ thống tạo cluster, cloud API, inventory hạ tầng |
| Tên context kubeconfig | `workload-dev-admin` | Máy hoặc pipeline chạy `kubectl` |
| Tên đăng ký trong Argo CD | `dev-ap-southeast-1-payments-01` | UI, CLI, `destination.name`, tham số `name` của Cluster generator |
| URL Kubernetes API | `https://api.c-001.example.com:6443` | Kết nối và `destination.server` |
| Tên Kubernetes Secret đăng ký | `cluster-c-001` | Object lưu cấu hình tại namespace Argo CD |
| ID do danh mục nền tảng quản lý | `c-001` | Khóa đối chiếu ổn định qua các hệ thống |

Trong Cluster Secret, `metadata.name` là tên object Kubernetes; `data.name` hoặc `stringData.name` là tên đăng ký cluster. Đổi một trường không đồng nghĩa trường kia đổi theo. Tên context trên laptop lại nằm ngoài Secret đó.

Không dùng URL API làm khóa con người phải ghi nhớ. Endpoint có thể đổi khi điều chỉnh mạng hoặc thay cluster. Cũng không dùng một tên hiển thị tùy ý làm bằng chứng rằng hai hồ sơ trỏ tới cùng một hạ tầng; cần đối chiếu ID hạ tầng và endpoint thực.

Một chính sách danh mục nên định nghĩa ID ổn định và khi nào phải cấp ID mới. Ví dụ: `c-001` gắn với một vòng đời cluster; xây cluster thay thế hoàn toàn sẽ nhận `c-017`, dù vẫn phục vụ đội payments. Quy tắc này do nền tảng tổ chức quyết định, không phải một field danh tính toàn cục mà Argo CD tự sinh cho mọi hệ thống.

## 2. Tách danh mục, đăng ký và trạng thái quan sát

Ba nguồn thông tin cần phối hợp nhưng không nên bị đánh đồng:

```mermaid
flowchart TD
    C[Danh mục mong muốn: ID, owner, phân loại, vòng đời] --> R[Cluster registration và metadata]
    R --> S[Cluster generator chọn tập đích]
    S --> A[Applications]
    O[Trạng thái quan sát: kết nối, phiên bản, lần kiểm tra] --> D[Đối chiếu với danh mục]
    C --> D
    R --> D
    D --> F[Xử lý thiếu, thừa, sai nhãn hoặc mất kết nối]
```

**Danh mục mong muốn** trả lời cluster nào cần được quản lý và được phép dùng vào việc gì. **Đăng ký live** trả lời Argo CD hiện biết những cluster nào cùng cấu hình kết nối tương ứng. **Trạng thái quan sát** trả lời lần gần nhất kết nối hoặc đối soát có thành công không.

Ví dụ, nhãn `lifecycle=active` là một quyết định quản trị. Nó không chứng minh API server đang reachable. Trạng thái kết nối Successful cũng không chứng minh cluster đã được phê duyệt nhận ứng dụng prod. Tách hai ý nghĩa này giúp không dùng thông tin sai mục đích.

Không lưu token, private key hoặc toàn bộ kubeconfig vào danh mục metadata. Danh mục có thể chứa tham chiếu tới nguồn credential và người chịu trách nhiệm xoay vòng; giá trị credential thật được quản lý bằng cơ chế secret phù hợp. Nhờ vậy người cần tra owner không phải được đọc credential của mọi cluster.

## 3. Quy ước tên dễ đọc và đủ ổn định

Một mẫu tên có thể là `<environment>-<region>-<purpose>-<sequence>`, chẳng hạn:

```text
dev-ap-southeast-1-payments-01
staging-ap-southeast-1-shared-01
prod-ap-southeast-2-payments-02
```

Đây là quy ước minh họa, không phải schema bắt buộc của Argo CD. Chọn một thứ tự và từ điển giá trị nhất quán; tránh trộn `production`, `prod`, `prd` nếu chúng có cùng nghĩa. Giữ chữ thường và dấu gạch nối giúp tên được dùng lại thuận tiện trong resource Kubernetes.

Đừng nhồi mọi thông tin vào tên. Owner có thể đổi, trạng thái bảo trì thay đổi thường xuyên và một cluster có thể phục vụ nhiều nhóm ứng dụng. Những thuộc tính đó phù hợp với metadata riêng hơn là buộc đổi tên cluster mỗi lần cập nhật.

| Nên thể hiện trong tên | Nên để ở metadata riêng |
|---|---|
| Mục đích ổn định, môi trường chính, vùng hoặc mã định danh dễ đọc | Owner hiện tại, lifecycle, được enroll hay chưa |
| Số thứ tự phân biệt cluster tương tự | URL runbook, ticket, lịch kiểm tra credential |
| Thành phần thật sự giúp phân biệt đích | Phiên bản Kubernetes thay đổi sau mỗi nâng cấp |

Tên dài cũng có thể làm tên Application được ghép từ template vượt giới hạn. Cần kiểm tra **tên kết quả hoàn chỉnh**, không chỉ từng phần. Cách đặt tên Application bằng ID ngắn ở phần lab giúp giảm phụ thuộc vào độ dài tên hiển thị.

Nếu dùng Cluster generator, `nameNormalized` chuyển tên về dạng chữ thường, số, `-` hoặc `.`. Nó giúp tên có dấu gạch dưới không làm hỏng resource name, nhưng không bảo đảm duy nhất. Hai tên như `prod_eu` và `prod-eu` có thể cùng chuẩn hóa thành `prod-eu`. Xem [Cluster Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

## 4. Thiết kế bộ nhãn có từ điển giá trị rõ ràng

Sử dụng prefix thuộc tổ chức để tránh đụng với controller khác. Trong bài dùng `fleet.example.com/`; khi triển khai thật, thay bằng domain/prefix do tổ chức quản lý.

| Key | Ví dụ giá trị | Ý nghĩa trong quy ước của bài |
|---|---|---|
| `fleet.example.com/id` | `c-001` | ID ổn định của hồ sơ cluster |
| `fleet.example.com/environment` | `dev`, `staging`, `prod` | Phân loại môi trường ở cấp cluster |
| `fleet.example.com/region` | `ap-southeast-1` | Vùng đặt cluster |
| `fleet.example.com/owner` | `payments-platform` | Nhóm chịu trách nhiệm |
| `fleet.example.com/purpose` | `workload`, `management`, `sandbox` | Mục đích chính |
| `fleet.example.com/lifecycle` | `onboarding`, `active`, `retiring` | Trạng thái quản trị mong muốn |
| `fleet.example.com/enrolled` | `"true"`, `"false"` | Có tham gia luồng phân phối dùng selector tương ứng hay không |

Các key này là quy ước tự thiết kế, không phải nút điều khiển tích hợp sẵn. `enrolled=false` chỉ có tác dụng với ApplicationSet thực sự kiểm tra nhãn đó. Nó không tự dừng mọi Application đang trỏ tới cluster.

Kubernetes yêu cầu key/value nhãn theo cú pháp và giới hạn nhất định; phần tên key và value thường tối đa 63 ký tự, prefix có cú pháp DNS riêng. Dùng chuỗi có dấu nháy cho `"true"`, `"false"` trong YAML. Label value là chuỗi, không phải boolean YAML. Tham khảo [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Một nhãn có một giá trị cho một key. Nếu cluster dùng chung cho nhiều team, `owner` chỉ nên biểu diễn chủ sở hữu vận hành chính, không giả vờ biểu diễn mọi tenant. Quyền và cấu hình theo namespace/project cần được mô hình hóa ở cấp tương ứng.

Không lấy việc ai cũng có thể sửa label làm cơ chế phê duyệt prod. Nếu label tham gia selector của luồng production, quyền sửa metadata đó cũng có ảnh hưởng triển khai và cần được giới hạn theo trách nhiệm thực tế.

## 5. Dùng annotation cho thông tin mô tả

Annotation phù hợp với URL, văn bản hoặc tham chiếu dài không cần selector:

```yaml
metadata:
  annotations:
    catalog.example.com/runbook: https://ops.example.com/runbooks/c-001
    catalog.example.com/infrastructure-ref: cloud-account-a/cluster-resource-001
    catalog.example.com/change-ref: CHG-1042
    catalog.example.com/credential-owner: platform-access
```

Đoạn trên chỉ là fragment metadata để hợp nhất vào nguồn đang quản lý Cluster Secret. Nó không phải một Secret hoàn chỉnh để ghi đè lên object đăng ký đang chứa cấu hình kết nối.

| Loại thông tin | Nơi phù hợp |
|---|---|
| Chọn dev trong một vùng | Label |
| Link runbook | Annotation |
| ID hạ tầng dài hoặc đường dẫn hồ sơ | Annotation hoặc trường danh mục |
| Danh sách credential và giá trị token | Hệ thống quản lý secret, không phải label/annotation |
| Lần kiểm tra kết nối và lỗi gần nhất | Trạng thái quan sát/báo cáo vận hành |

Cluster generator có thể đưa nhiều label/annotation thành tham số template. Với key có dấu `.` hoặc `/`, dùng `index` khi truy cập bằng Go template, ví dụ `{{ index .metadata.labels "fleet.example.com/id" }}`. Không dùng một đường truy cập dấu chấm dài như thể cả key là các map lồng nhau.

Không dùng annotation do Argo CD hoặc kubectl quản lý làm khóa danh mục. Những annotation phục vụ tracking, refresh hoặc lưu trạng thái công cụ có vòng đời riêng; một số còn không được Cluster generator đưa ra template theo tài liệu hiện hành.

## 6. Ví dụ một hồ sơ danh mục và metadata tương ứng

Một danh mục khai báo có thể lưu hồ sơ không chứa credential như sau:

```yaml
schemaVersion: 1
clusters:
  - id: c-001
    argocdInstance: management-primary
    argocdName: dev-ap-southeast-1-payments-01
    registrationSecret: cluster-c-001
    server: https://api.c-001.example.com:6443
    environment: dev
    region: ap-southeast-1
    owner: payments-platform
    purpose: workload
    lifecycle: active
    enrolled: true
    infrastructureRef: cloud-account-a/cluster-resource-001
    credentialRef: cluster-access/c-001
    runbook: https://ops.example.com/runbooks/c-001
```

Đây là **schema danh mục minh họa**, không phải Kubernetes resource hay CustomResource được Argo CD tự hiểu. Không chạy `kubectl apply` trực tiếp lên tài liệu này. Cần quy trình hoặc công cụ chuyển đổi đã được định nghĩa nếu muốn sinh Cluster Secret từ danh mục.

Một Cluster Secret tương ứng có metadata như sau; phần `stringData` kết nối được mô tả để thấy ánh xạ, còn credential thực phải được cung cấp qua hệ thống đã chọn:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: cluster-c-001
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
    fleet.example.com/id: c-001
    fleet.example.com/environment: dev
    fleet.example.com/region: ap-southeast-1
    fleet.example.com/owner: payments-platform
    fleet.example.com/purpose: workload
    fleet.example.com/lifecycle: active
    fleet.example.com/enrolled: "true"
  annotations:
    catalog.example.com/runbook: https://ops.example.com/runbooks/c-001
    catalog.example.com/infrastructure-ref: cloud-account-a/cluster-resource-001
type: Opaque
stringData:
  name: dev-ap-southeast-1-payments-01
  server: https://api.c-001.example.com:6443
  namespaces: metadata-lab
  clusterResources: "false"
  config: '<JSON_KET_NOI_HOP_LE_DO_HE_THONG_SECRET_CUNG_CAP>'
```

Không apply placeholder `config`. Với một đăng ký đã hoạt động, chỉnh metadata trong nguồn sở hữu thay vì dựng một Secret mới bằng mẫu này. Nhãn `argocd.argoproj.io/secret-type: cluster` dùng để Argo CD nhận diện object; không thay nó bằng nhãn catalog tự đặt. Cấu trúc đăng ký chính thức được mô tả tại [Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Trong quy ước trên, danh mục là nơi quyết định owner/environment/lifecycle; secret controller sở hữu credential; Argo CD quan sát kết nối. Cần phân định field được từng bên quản lý để một hệ thống không vô tình ghi lại dữ liệu của hệ thống khác.

## 7. Chọn tập cluster theo điều kiện dương và có độ phủ rõ ràng

Một selector như `environment != prod` có thể chọn cả object **không có** nhãn environment. Vì thế không nên dùng nó như bảo đảm rằng chỉ cluster dev được nhận ứng dụng. Với tập đích nhạy cảm, ưu tiên điều kiện dương: environment phải là dev, purpose phải là workload và enrolled phải bằng true.

```yaml
clusters:
  selector:
    matchLabels:
      fleet.example.com/environment: dev
      fleet.example.com/purpose: workload
      fleet.example.com/lifecycle: active
      fleet.example.com/enrolled: "true"
    matchExpressions:
      - key: fleet.example.com/id
        operator: Exists
```

Các điều kiện trong selector này cùng phải thỏa mãn. `Exists` yêu cầu có key ID nhưng không thay cho kiểm tra giá trị ID hợp lệ, không rỗng và duy nhất. Nếu dùng `In`, các giá trị trong cùng một yêu cầu là những lựa chọn; nhiều yêu cầu vẫn kết hợp theo AND.

Cần biết tập kết quả kỳ vọng trước khi tạo hoặc sửa ApplicationSet. Ví dụ danh mục có ba hồ sơ:

| ID | Environment | Purpose | Lifecycle | Enrolled | Được selector trên chọn? |
|---|---|---|---|---|---|
| c-001 | dev | workload | active | true | Có |
| c-002 | dev | workload | onboarding | false | Không |
| c-003 | prod | workload | active | true | Không |

Một cluster đang mất kết nối vẫn có thể nằm trong tập được chọn nếu metadata thỏa điều kiện. Selector không phải phép kiểm tra health động. Tách kiểm tra đăng ký/kết nối khỏi quyết định enroll để vận hành có thể giải thích tại sao cluster được chọn.

## 8. Kiểm kê live mà không xuất credential

Đầu tiên xem danh sách đăng ký và metadata Secret:

```bash
argocd cluster list
kubectl --context management -n argocd get secrets \
  -l argocd.argoproj.io/secret-type=cluster \
  -L fleet.example.com/id,fleet.example.com/environment,fleet.example.com/owner,fleet.example.com/lifecycle,fleet.example.com/enrolled
```

`management` là context của cluster đang cài Argo CD. Thay tên và namespace nếu bản cài thực khác. Lệnh liệt kê Secret ở dạng bảng chỉ đưa ra metadata cần cho inventory; không cần giải mã `config`, token hoặc private key.

Để kết hợp tên đăng ký, server và nhãn thành bảng, có thể đọc API Argo CD qua CLI rồi chỉ chọn field cần thiết. Ví dụ PowerShell:

```powershell
$registeredClusters = argocd cluster list -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) {
  throw 'Không đọc được danh sách cluster'
}

$clusterRows = foreach ($entry in $registeredClusters) {
  [pscustomobject]@{
    ID = [string]$entry.labels.'fleet.example.com/id'
    Name = [string]$entry.name
    Server = [string]$entry.server
    Environment = [string]$entry.labels.'fleet.example.com/environment'
    Owner = [string]$entry.labels.'fleet.example.com/owner'
    Purpose = [string]$entry.labels.'fleet.example.com/purpose'
    Lifecycle = [string]$entry.labels.'fleet.example.com/lifecycle'
    Enrolled = [string]$entry.labels.'fleet.example.com/enrolled'
    Connection = [string]$entry.info.connectionState.status
  }
}
$clusterRows | Sort-Object ID, Name | Format-Table -AutoSize
```

Đối chiếu định dạng JSON của CLI trên phiên bản đang cài trước khi dùng đoạn này làm công cụ vận hành lâu dài. Bảng đã chọn chỉ chứa metadata và trạng thái; không xuất toàn bộ response vào một báo cáo danh mục công khai.

Nên ghi thời điểm quan sát và Argo CD instance đi kèm mỗi bản kiểm kê. Tên `c-001` trong một instance không tự chứng minh tương ứng với một bản ghi cùng tên ở instance khác. Với hệ thống nhiều Argo CD, danh mục cần thể hiện quan hệ một cluster hạ tầng được đăng ký ở những instance nào và ai sở hữu từng đăng ký.

Kết quả kiểm kê thường rơi vào bốn nhóm: có trong cả danh mục và live; có trong danh mục nhưng chưa đăng ký; có live nhưng không có hồ sơ được quản lý; có ở cả hai nhưng metadata/endpoint lệch nhau. Xử lý từng nhóm theo nguyên nhân thay vì tự xóa mọi object “thừa”.

## 9. Kiểm tra tính duy nhất và các giá trị bắt buộc

Một danh mục dùng cho tự động hóa cần có các ràng buộc rõ ràng, có thể kiểm tra trước khi merge thay đổi:

| Ràng buộc | Lý do |
|---|---|
| ID không rỗng, theo mẫu đã chọn và duy nhất trong phạm vi danh mục | Tránh hai cluster sinh cùng tên Application |
| Tên đăng ký duy nhất theo quy ước của từng Argo CD instance | Tránh người dùng hoặc destination tham chiếu nhầm |
| Secret name và namespace đúng nguồn sở hữu | Tránh cập nhật nhầm object chứa credential |
| Owner thuộc danh sách nhóm có thật | Có người xử lý sự cố và thay đổi vòng đời |
| Environment/purpose/lifecycle thuộc từ điển | Không bỏ sót do `prod` khác `production` |
| Enrolled có giá trị rõ ràng | Không coi thiếu nhãn là đồng ý nhận ứng dụng |
| Endpoint được đối chiếu với ID hạ tầng | Tránh tên đúng nhưng trỏ nhầm cluster |
| Tên Application render ra không trùng và hợp lệ | Hợp lệ từng tên cluster chưa đủ |

Ví dụ kiểm tra sơ bộ các ID của nhóm workload trong bảng PowerShell vừa đọc:

```powershell
$managedRows = @($clusterRows | Where-Object { $_.Purpose -eq 'workload' })
$invalidIDs = @($managedRows | Where-Object {
  -not $_.ID -or $_.ID.Length -gt 40 -or
  $_.ID -notmatch '^[a-z0-9]([a-z0-9-]*[a-z0-9])?$'
})
$duplicateIDs = @($managedRows | Group-Object ID | Where-Object { $_.Count -gt 1 })
$missingOwners = @($managedRows | Where-Object { -not $_.Owner })

if ($invalidIDs.Count -or $duplicateIDs.Count -or $missingOwners.Count) {
  throw 'Danh mục live có ID hoặc owner cần xử lý trước khi triển khai'
}
```

Mẫu ID tối đa 40 ký tự là quy ước của bài, không phải một giới hạn riêng của Argo CD. Script không thay thế đối chiếu với nguồn danh mục, không kiểm tra quyền truy cập và không chứng minh cluster đang khỏe. Nó cũng chưa kiểm tra các đăng ký không có `purpose=workload`; đó phải là một mục đối chiếu riêng để tránh che mất object chưa được phân loại.

Đừng tự gộp hai hồ sơ chỉ vì endpoint giống nhau. Có thể có đăng ký theo project/phạm vi khác nhau có chủ đích; cũng có thể là cấu hình trùng ngoài ý muốn. Cần xem instance, project, namespace, credential và nguồn sở hữu trước khi kết luận. Trong lab, mỗi cluster chỉ có một đăng ký chuẩn để phép chọn đích dễ kiểm chứng.

## 10. Cập nhật tên và metadata bằng đúng nguồn sở hữu

Nếu đăng ký được quản lý bằng Git hoặc secret controller, sửa tại nguồn đó. Patch live có thể bị reconcile ghi lại. Nếu đăng ký do quy trình CLI sở hữu, kiểm tra các cờ của phiên bản hiện cài:

```bash
argocd cluster set --help
```

CLI có cờ `--name`, `--label` và `--annotation`. Một lệnh chỉ đổi tên có dạng:

```bash
argocd cluster set dev-ap-southeast-1-payments-01 \
  --name dev-ap-southeast-1-payments-02
```

Đây là thao tác thay đổi tham chiếu có thể đang được sử dụng; cần thực hiện quy trình đổi tên ở phần 13 trước khi chạy thật. Không thêm cờ namespace chỉ vì ví dụ trong tài liệu có nó: điều đó sẽ thay thêm phạm vi quản lý trong cùng một lần sửa.

Đặc biệt, không giả định `argocd cluster set --label key=value` luôn hợp nhất một key vào toàn bộ map label hiện tại. Mã nguồn nhánh stable được đối chiếu truyền map label và cập nhật field labels; vì vậy phải xem xét khả năng thay map, làm mất các nhãn không có trong yêu cầu. Cần đọc lại metadata sau thao tác trên đúng phiên bản. Tham khảo [cluster set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_set/), [mã CLI](https://github.com/argoproj/argo-cd/blob/stable/cmd/argocd/commands/cluster.go) và [API cập nhật cluster](https://github.com/argoproj/argo-cd/blob/stable/server/cluster/cluster.go).

Trong lab có ownership trực tiếp trên metadata Secret, lệnh sau chỉ sửa các key chỉ định và giữ những key còn lại:

```bash
kubectl --context management -n argocd label secret cluster-c-002 \
  fleet.example.com/lifecycle=active \
  fleet.example.com/enrolled=true \
  --overwrite
```

Chỉ dùng sau khi đã kiểm tra ảnh hưởng selector và xác nhận Secret đúng cluster. Với GitOps, thay cùng các giá trị trong nguồn khai báo rồi để hệ thống triển khai. Dù dùng cách nào, đọc lại cả metadata và tập Application được sinh để chứng minh thay đổi có hiệu lực như dự kiến.

## 11. Lab: dùng danh mục để chọn hai cluster theo từng bước

Chuẩn bị hai cluster dùng thử đã đăng ký, kết nối được và có quyền quản lý ConfigMap trong namespace `metadata-lab`. Namespace này được tạo trước trên cả hai cluster. Không dùng endpoint hoặc credential production trong phép thử.

Thiết lập hồ sơ ban đầu:

| ID | Secret | Environment | Purpose | Lifecycle | Enrolled | Nhãn catalog-lab |
|---|---|---|---|---|---|---|
| c-001 | cluster-c-001 | dev | workload | active | true | true |
| c-002 | cluster-c-002 | dev | workload | onboarding | false | true |

`Nhãn catalog-lab` trong bảng là key `fleet.example.com/catalog-lab`. Nó dành riêng để cô lập tập đích của lab; không gắn nó vào các đăng ký khác. Các key ID, owner, region và tên đã được khai báo như quy ước bên trên.

Tạo repo lab chứa `catalog/probe/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-probe
data:
  message: selected-by-cluster-catalog
```

Tạo AppProject `catalog-lab` trong namespace `argocd`, cho phép repo và hai destination cụ thể. Thay URL repo và server bằng dữ liệu thật:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: catalog-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/catalog-lab.git
  destinations:
    - server: https://api.c-001.example.com:6443
      namespace: metadata-lab
    - server: https://api.c-002.example.com:6443
      namespace: metadata-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

AppProject cho phép đích và loại resource, còn Kubernetes RBAC đích phải thực sự cấp quyền cần thiết. Nhãn `owner=payments-platform` không tự cấp quyền cho nhóm người dùng tương ứng.

ApplicationSet sau chỉ chọn những cluster được enroll rõ ràng. Nó dùng ID ổn định để đặt tên Application và server từ đăng ký làm destination:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: catalog-probe
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - clusters:
        selector:
          matchLabels:
            fleet.example.com/catalog-lab: "true"
            fleet.example.com/environment: dev
            fleet.example.com/purpose: workload
            fleet.example.com/lifecycle: active
            fleet.example.com/enrolled: "true"
          matchExpressions:
            - key: fleet.example.com/id
              operator: Exists
  syncPolicy:
    applicationsSync: create-update
  template:
    metadata:
      name: 'catalog-probe-{{ index .metadata.labels "fleet.example.com/id" }}'
      labels:
        app.kubernetes.io/part-of: catalog-lab
        fleet.example.com/id: '{{ index .metadata.labels "fleet.example.com/id" }}'
      annotations:
        catalog.example.com/cluster-name: '{{.name}}'
    spec:
      project: catalog-lab
      source:
        repoURL: https://git.example.com/platform/catalog-lab.git
        targetRevision: '<COMMIT_SHA_THUC_CUA_LAB>'
        path: catalog/probe
      destination:
        server: '{{.server}}'
        namespace: metadata-lab
```

Thay commit placeholder trước khi apply. Project là giá trị cố định, không lấy từ nhãn mà người khác có thể sửa để tự chọn project rộng hơn. Template không bật automated sync: bước đầu chỉ kiểm tra Application nào được sinh; việc ghi ConfigMap được thực hiện thủ công sau khi xem diff.

Policy `applicationsSync: create-update` nhằm tránh controller tự xóa Application bị mất khỏi đầu ra generator trong phép thử. Phải xác minh policy hiệu lực của controller và việc cho phép override theo bản cài; đừng coi field trong YAML là bằng chứng duy nhất. Policy này không đóng băng workload và không bảo vệ mọi đường xóa, chẳng hạn owner deletion/garbage collection.

Kiểm tra các Application:

```bash
kubectl --context management -n argocd get applications \
  -l app.kubernetes.io/part-of=catalog-lab
kubectl --context management -n argocd get applicationset catalog-probe -o yaml
```

Ban đầu chỉ kỳ vọng `catalog-probe-c-001`. Chưa được có `catalog-probe-c-002`; nếu xuất hiện, kiểm tra label live và selector trước khi sync. Nếu số lượng lớn hơn dự kiến, dừng ở bước kiểm tra tập đích, không sync hàng loạt.

## 12. Lab: enroll cluster thứ hai và kiểm chứng kết quả

Sau khi `c-001` có Application đúng đích, kiểm tra diff và sync phép thử nhỏ:

```bash
argocd app get catalog-probe-c-001
argocd app diff catalog-probe-c-001
argocd app sync catalog-probe-c-001
argocd app wait catalog-probe-c-001 --sync --timeout 120
```

Đọc ConfigMap bằng context của đúng cluster `c-001` trong môi trường lab:

```bash
kubectl --context workload-c-001 -n metadata-lab get configmap catalog-probe
```

`workload-c-001` là tên context minh họa; nó không tự tồn tại chỉ vì danh mục có ID đó. Thay bằng context đã đối chiếu với endpoint `c-001`.

Tiếp theo, đánh giá `c-002` đã sẵn sàng về đăng ký, quyền và namespace chưa. Khi đạt yêu cầu, cập nhật nguồn metadata để `lifecycle=active`, `enrolled="true"`; nếu ownership trực tiếp trong lab thì có thể dùng lệnh label ở phần 10. Giữ nguyên ID, Secret name và server.

Kỳ vọng đầu ra ApplicationSet tăng thêm đúng một Application: `catalog-probe-c-002`. Xem destination trước khi sync:

```bash
kubectl --context management -n argocd get application catalog-probe-c-002 \
  -o jsonpath='{.spec.destination.server}'
argocd app diff catalog-probe-c-002
argocd app sync catalog-probe-c-002
kubectl --context workload-c-002 -n metadata-lab get configmap catalog-probe
```

Các bằng chứng cần ghi lại là tập ID được selector chọn trước/sau, danh sách Application trước/sau, server của từng Application và ConfigMap trên từng cluster. Việc chỉ thấy hai Secret không đủ chứng minh hai Application đã tới đúng hai đích.

Không lấy việc gỡ nhãn khỏi `c-001` làm thao tác “pause workload”. Với policy create-update thực sự hiệu lực, Application cũ có thể được giữ lại và vẫn tiếp tục hoạt động theo syncPolicy của chính nó. Với policy cho phép delete, thay đổi selector có thể xóa Application. Hai hành vi này cần được thử có chủ đích sau khi xác định retention và finalizer, không suy từ tên nhãn.

Nếu muốn kiểm tra label thiếu, dùng một cluster lab chưa được enroll hoặc chỉnh một bản thử có dự kiến tác động rõ ràng. `missingkey=error` không thay thế schema kiểm tra mọi cách dùng `index`; key tồn tại mà giá trị rỗng cũng có thể tạo tên Application sai. Kiểm tra danh mục trước khi render vẫn cần thiết.

## 13. Đổi tên, thay endpoint và rút cluster khỏi danh mục

Trước khi đổi tên đăng ký, kiểm kê những nơi tham chiếu tới tên đó:

- Application dùng `destination.name`.
- Template ApplicationSet ghép `.name` hoặc `.nameNormalized` vào tên Application, source path hay tham số khác.
- Pipeline, script, dashboard hoặc runbook chọn cluster theo tên.
- Danh mục, metadata annotation và hệ thống quản lý đăng ký.

Nếu template dùng `{{.nameNormalized}}-app`, đổi tên cluster có thể sinh một Application tên mới và khiến tên cũ biến mất khỏi đầu ra. Tùy policy, Application cũ có thể bị xóa hoặc bị giữ lại. Khi cả hai cùng trỏ vào resource cũ, có thể xuất hiện quản lý chồng chéo; khi có finalizer, xóa Application còn có thể kéo theo xóa workload.

Trong lab, tên Application lấy từ ID `c-001`, còn tên đăng ký chỉ được ghi vào annotation. Nếu chỉ đổi tên đăng ký, giữ ID và server, template này không yêu cầu tạo tên Application mới. Tuy nhiên, vẫn phải kiểm kê các Application khác dùng `destination.name`; cách thiết kế một template không bảo vệ toàn bộ hệ thống khỏi đổi tên.

Thay `server` là thay đường kết nối hoặc đích, không phải chỉ sửa nhãn mô tả. Cần kiểm tra endpoint mới thật sự thuộc cluster nào, CA/credential, AppProject destination và workload cũ. Nếu cùng Application được đổi sang cluster thay thế, Argo CD không tự biến thao tác đó thành quy trình di chuyển dữ liệu và dọn sạch mọi resource ở đích cũ.

Với rút cluster khỏi fleet, nên chia quyết định thành các phần rõ ràng:

1. Xác định có ngừng nhận ứng dụng mới, ngừng promotion, giữ workload hay xóa workload.
2. Kiểm kê mọi ApplicationSet selector và Application trực tiếp liên quan.
3. Chọn policy giữ/xóa Application và xử lý finalizer trước khi thay tập generator.
4. Thay metadata hoặc nguồn đăng ký theo kế hoạch, quan sát đầu ra mới.
5. Chuyển hoặc dọn workload theo quyết định đã chọn.
6. Thu hồi đăng ký, credential và quyền đích khi không còn cần.
7. Giữ hồ sơ lịch sử với ID và mốc kết thúc vòng đời phù hợp.

Không dùng `lifecycle=retiring` như bằng chứng mọi workload đã dừng. Nếu selector chỉ chọn active, nhãn retiring có thể làm mất phần tử; nếu selector không kiểm tra lifecycle, nó không thay đổi tập đích. Ý nghĩa vận hành phải được tạo bởi cấu hình và quy trình thực tế.

## 14. Các ngoại lệ và kiểm tra vận hành thường xuyên

**Local cluster là trường hợp đặc biệt.** Argo CD có local cluster mặc định nơi chính nó chạy. Local cluster mặc định có thể không có Cluster Secret; selector dựa trên nhãn Secret sẽ không chọn nó như một đăng ký đã có nhãn. Nếu muốn local cluster tham gia catalog bằng nhãn, cần tạo/quản lý đăng ký local rõ ràng theo tài liệu, không kết luận nó đã bị xóa chỉ vì không nằm trong bảng Secret. Xem [Deploying to the local cluster](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/#deploying-to-the-local-cluster).

**Nhãn phiên bản có thể do controller quản lý.** Tính năng auto-label cluster info có thể cập nhật nhãn phiên bản Kubernetes. Không để pipeline danh mục liên tục ghi lại một phiên bản quan sát cũ. Nếu selector phụ thuộc phiên bản, kiểm tra định dạng ở đúng Argo CD release và nhớ rằng selector nhãn là so khớp giá trị, không phải tự tính khoảng semantic version.

**Một cluster dùng chung không có nghĩa mọi workload cùng môi trường.** Cluster-level environment nên có nghĩa thống nhất. Nếu cluster có cả namespace dev và staging, cần mô hình theo namespace/project hoặc phân loại cluster shared, tránh để một label đơn đại diện sai cho mọi ứng dụng.

| Vấn đề | Cần kiểm tra | Kết quả xử lý mong muốn |
|---|---|---|
| Cluster không được chọn | Secret label live, selector, local cluster, lifecycle/enrolled | Giải thích được vì sao thiếu phần tử |
| Sinh Application trùng tên | ID trùng, nameNormalized va chạm, nhiều generator | Tên kết quả duy nhất theo quy ước |
| Nhãn mới liên tục bị mất | Git/secret controller/CLI cùng sửa metadata | Có nguồn sở hữu field rõ ràng |
| Owner đã đổi nhưng runbook cũ | Danh mục và annotation chưa đồng bộ | Có nhóm xử lý thật và tham chiếu đúng |
| Cluster active nhưng mất kết nối | Trạng thái quản trị khác trạng thái kết nối | Sửa kết nối hoặc điều chỉnh quyết định enroll phù hợp |
| Đổi tên gây Application mới | Template và destination phụ thuộc tên | Có kế hoạch chuyển tham chiếu và xử lý Application cũ |
| Bỏ nhãn nhưng workload vẫn sync | Application được giữ lại, syncPolicy vẫn hoạt động | Không coi nhãn là nút pause toàn hệ thống |
| Xóa đăng ký dẫn tới xóa workload | Generator mất phần tử, policy delete, finalizer | Xử lý retention trước khi sửa tập đích |
| Bảng Secret thiếu in-cluster | Local cluster mặc định không có Secret | Inventory thể hiện ngoại lệ đúng bản chất |

Một danh mục tốt cho phép trả lời nhanh: cluster này là ai, đăng ký ở đâu, thuộc ai, vì sao được chọn, đang kết nối ra sao và thay đổi metadata sẽ ảnh hưởng những Application nào. Hãy giữ ID ổn định, dùng ít nhãn có định nghĩa rõ, cập nhật đúng nguồn sở hữu và đối chiếu tập đích trước mỗi thay đổi có khả năng mở rộng hoặc thu hẹp fleet.