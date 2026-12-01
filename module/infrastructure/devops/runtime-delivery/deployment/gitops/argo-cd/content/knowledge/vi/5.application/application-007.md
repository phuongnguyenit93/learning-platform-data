# Quản lý labels, annotations và thông tin hiển thị

Khi số lượng Application tăng lên, tên ứng dụng không đủ để trả lời nhanh: ứng dụng thuộc nhóm nào, chạy ở môi trường nào, xem hướng dẫn vận hành ở đâu và ai chịu trách nhiệm cập nhật thông tin. Labels, annotations và `spec.info` giúp đưa ngữ cảnh đó đến đúng nơi người vận hành đang làm việc.

Bài này hướng dẫn tổ chức metadata của Application, lọc ứng dụng bằng label, bổ sung thông tin và liên kết trong UI, rồi quản lý các trường đó từ nguồn khai báo. Bạn cũng sẽ phân biệt metadata trên Application với metadata trên workload và những key Argo CD dùng để điều khiển hành vi.

## 1. Chọn đúng vị trí lưu thông tin

Ba nơi thường dùng có vai trò khác nhau:

| Vị trí | Phù hợp với | Ví dụ |
| --- | --- | --- |
| `metadata.labels` của Application | Giá trị ngắn, có quy ước, cần chọn/lọc theo nhóm | Team, môi trường, hệ thống, mức độ quan trọng |
| `metadata.annotations` của Application | Ghi chú, URL, dữ liệu bổ sung hoặc chỉ dẫn cho công cụ hiểu key đó | Mô tả, link runbook, tùy chọn giao diện |
| `spec.info` của Application | Các dòng thông tin thêm để người dùng đọc trong trang chi tiết | Đơn vị vận hành, mục đích lab, đầu mối hỗ trợ |

Quy tắc lựa chọn thực tế: nếu cần truy vấn “cho tôi các Application thuộc team platform và môi trường lab”, dùng labels. Nếu cần câu mô tả dài hoặc URL, dùng annotation riêng hoặc cơ chế hiển thị phù hợp. Nếu cần vài dòng có nhãn trong phần chi tiết, dùng `spec.info`.

Một trường không tự thay thế trường khác. Viết `Environment: production` trong `spec.info` không tạo label dùng được với `-l`; label `team=platform` cũng không tự trở thành một liên kết tới trang của nhóm.

Các giá trị này giúp mô tả cấu hình, nhưng không chứng minh cấu hình thực tế. Label môi trường không quyết định destination; label team không cấp quyền triển khai. Khi cần biết cluster/namespace hoặc phạm vi quyền, vẫn phải đọc destination, project và các chính sách liên quan.

## 2. Thiết kế labels có thể dùng nhất quán

### 2.1. Dùng key và value ngắn, ổn định

Ví dụ metadata của một Application:

```yaml
metadata:
  name: first-web
  namespace: argocd
  labels:
    training.example.com/team: platform
    training.example.com/environment: lab
    app.kubernetes.io/name: first-web
    app.kubernetes.io/part-of: learning-platform
```

Prefix `training.example.com` là miền minh họa dành cho key của tổ chức. Trong hệ thống thật, chọn prefix mà đội của bạn quản lý, thống nhất tên key và tập giá trị. Tránh cùng dùng `env`, `environment`, `stage` cho một ý nghĩa nếu không có lý do rõ ràng.

Label key có phần tên và prefix DNS tùy chọn; phần tên tối đa 63 ký tự. Label value cũng tối đa 63 ký tự, có quy tắc ký tự cụ thể và không phù hợp để chứa URL hay một câu tiếng Việt dài. Các giá trị như `lab`, `staging`, `production` dễ dùng trong selector hơn mô tả tự do. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)

Giữ value ở dạng chuỗi rõ ràng khi có thể bị YAML hiểu thành kiểu khác:

```yaml
labels:
  training.example.com/cost-code: "1001"
  training.example.com/customer-facing: "false"
```

Đừng dùng timestamp, URL build dài hoặc ghi chú thay đổi như một hệ nhãn phân loại nếu nhu cầu chỉ là đọc thông tin. Hãy xác định dữ liệu nào thực sự cần lọc, ai cập nhật nó và lúc nào giá trị hết hiệu lực.

### 2.2. Hiểu nhãn chuẩn theo đúng ý nghĩa

Nhóm `app.kubernetes.io/...` là quy ước được Kubernetes khuyến nghị, chẳng hạn:

| Nhãn | Ý nghĩa mô tả |
| --- | --- |
| `app.kubernetes.io/name` | Tên ứng dụng |
| `app.kubernetes.io/component` | Thành phần trong kiến trúc, như frontend hoặc database |
| `app.kubernetes.io/part-of` | Hệ thống lớn hơn mà thành phần thuộc về |
| `app.kubernetes.io/version` | Phiên bản được người quản lý ghi nhận |
| `app.kubernetes.io/managed-by` | Công cụ quản lý tài nguyên |

Đây là quy ước metadata, không phải cơ chế bắt buộc tự tính toán giá trị. Ghi một version trên Application không đổi image và không tự cập nhật theo revision đã triển khai. Nếu dùng version để hiển thị, phải có nguồn cập nhật đáng tin cậy. [Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/)

Riêng `app.kubernetes.io/instance` còn có thể liên quan cơ chế tracking của Argo CD ở một số cấu hình. Không dùng key này như một nhãn team tùy ý; phần tracking được giải thích ở dưới.

## 3. Chọn và kiểm tra Application bằng labels

Giả sử Application nằm tại namespace `argocd` trên cluster cài Argo CD. Với context Kubernetes đúng, bạn có thể xem nhãn như các cột:

```bash
kubectl -n argocd get applications.argoproj.io -L training.example.com/team,training.example.com/environment
```

Lọc một nhãn:

```bash
kubectl -n argocd get applications.argoproj.io -l training.example.com/team=platform
```

Hoặc lọc hai điều kiện:

```bash
kubectl -n argocd get applications.argoproj.io -l 'training.example.com/team=platform,training.example.com/environment=lab'
```

Với Argo CD CLI đã đăng nhập đúng server và có quyền xem các ứng dụng:

```bash
argocd app list --app-namespace argocd -l 'training.example.com/team=platform,training.example.com/environment=lab'
```

Lệnh list hỗ trợ label selector, bao gồm so sánh, tập giá trị và kiểm tra key tồn tại. Các điều kiện được đưa vào cùng selector phải đồng thời thỏa mãn. Hãy dùng các selector đơn giản đã hiểu rõ khi lập danh sách cho thao tác vận hành. [argocd app list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_list/)

Kết quả lọc rỗng không tự chứng minh Application bị xóa: có thể nhãn chưa được ghi đúng, value khác quy ước, namespace Application khác, CLI đang ở instance khác hoặc tài khoản không thấy ứng dụng. Kiểm tra một Application cụ thể rồi so sánh metadata.

Trước khi dùng selector cho một thao tác tác động nhiều ứng dụng, luôn xem danh sách khớp trước. Thay nhãn có thể làm ứng dụng đi vào hoặc rời khỏi tập mà công cụ khác đang chọn; metadata cũng cần được review theo những hệ thống đang sử dụng nó.

## 4. Annotations lưu dữ liệu và chỉ dẫn theo key

### 4.1. Giá trị annotation là chuỗi

Ví dụ ghi chú riêng của tổ chức:

```yaml
metadata:
  annotations:
    training.example.com/description: "Ứng dụng web phục vụ bài thực hành GitOps."
    training.example.com/change-record: "LAB-104"
    training.example.com/reviewed: "true"
```

Key và value của annotation là chuỗi. Annotation có thể chứa nội dung không phù hợp với label; tuy vậy đừng xem metadata như kho lưu tài liệu hoặc thông tin xác thực. Giữ ghi chú ngắn và trỏ tới nguồn tài liệu được quản lý. Kubernetes không dùng annotation như label selector để nhóm object. [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/)

Annotation tùy chỉnh chỉ có tác dụng khi một người hoặc công cụ biết đọc nó. Đặt `training.example.com/reviewed: "true"` không tự tạo quy trình phê duyệt Argo CD. Quy ước này cần được giải thích rõ để người vận hành không nhầm dữ liệu tự khai báo với bằng chứng kiểm soát.

### 4.2. Không phải annotation nào cũng chỉ để đọc

Argo CD có nhiều key điều khiển hành vi: yêu cầu refresh, bỏ qua reconcile, cấu hình sync options, hook hoặc sync wave. Mỗi key có phạm vi tài nguyên và các giá trị được hỗ trợ. Một annotation chứa từ “skip” hoặc “ignore” có thể thay đổi cách hệ thống quan sát/triển khai, nên không sao chép nó chỉ để làm UI dễ nhìn hơn.

Tra bảng key chính thức để biết key áp dụng cho Application, ApplicationSet hay resource con. Một key đặt sai chỗ có thể không tác động tới nơi bạn mong muốn. Các yêu cầu tạm thời như refresh còn có thể được controller tiêu thụ rồi xóa, không nên mặc nhiên đóng đinh trong file khai báo dài hạn. [Annotations and Labels used by Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/)

## 5. Thêm thông tin đọc trong trang chi tiết bằng `spec.info`

`spec.info` là danh sách các cặp `name` và `value`:

```yaml
spec:
  info:
    - name: "Đơn vị vận hành"
      value: "Platform"
    - name: "Mục đích"
      value: "Lab đồng bộ ứng dụng Kubernetes từ Git"
    - name: "Hướng dẫn hỗ trợ"
      value: "Mở runbook trước khi xử lý lỗi sync"
```

Thông tin được hiển thị ở trang chi tiết Application. Đây là phần cấu hình của Application, không phải `metadata.info`, không phải một map tùy ý và không phải `status`. Mỗi mục cần giữ đúng cấu trúc có tên và giá trị. [Add extra Application info](https://argo-cd.readthedocs.io/en/stable/user-guide/extra_info/)

Dùng `info` cho nội dung người vận hành cần đọc nhanh. Nếu cần một liên kết bấm được trong UI, dùng cơ chế external link thay vì dựa vào việc một chuỗi URL trong info có thể được hiển thị theo cách nào đó.

Tránh những dòng dễ gây hiểu nhầm như `Trạng thái: Healthy` viết tay. Sync và health phải lấy từ kết quả đối soát, không phải ghi chú. Tương tự, một câu “đã deploy commit X” có thể lỗi thời ngay sau đợt triển khai tiếp theo nếu không có quy trình cập nhật.

## 6. Gắn liên kết vận hành và tùy chọn giao diện

### 6.1. External links trỏ tới runbook hoặc dashboard

Argo CD hỗ trợ annotation theo dạng `link.argocd.argoproj.io/{name}`. Ví dụ trên một resource:

```yaml
metadata:
  annotations:
    link.argocd.argoproj.io/runbook: "https://docs.example.com/runbooks/first-web"
    link.argocd.argoproj.io/dashboard: "https://monitoring.example.com/d/first-web"
```

Hậu tố key phân biệt các liên kết. Giá trị là URL HTTP(S); trong lab, thay URL mẫu bằng trang thật mà bạn có quyền truy cập. Liên kết xuất hiện gắn với resource tương ứng trong trang chi tiết Argo CD. Việc tự phát hiện URL từ Ingress là cơ chế riêng; thêm annotation link không tạo Ingress hay định tuyến truy cập tới ứng dụng. [External URL Links](https://argo-cd.readthedocs.io/en/stable/user-guide/external-url/)

Nếu muốn link gắn với Deployment trong cây resource, đặt annotation trên manifest Deployment. Nếu đặt trên Application, đó là metadata của Application; hãy kiểm tra vị trí hiển thị tương ứng của phiên bản UI đang dùng.

Chọn URL bền vững tới runbook hoặc dashboard chung. Không đưa token vào query string, dùng URL chia sẻ tạm có bí mật hoặc cho rằng người có quyền xem Argo CD đương nhiên được cấp quyền ở hệ thống bên ngoài.

### 6.2. Mặc định chế độ xem theo Application

Ví dụ chọn cây resource khi mở chi tiết:

```yaml
metadata:
  annotations:
    pref.argocd.argoproj.io/default-view: "tree"
```

Tài liệu UI mô tả các giá trị `tree`, `pods`, `network`, `list`. Với Pods view, có thể dùng `pref.argocd.argoproj.io/default-pod-sort` để chọn cách nhóm mặc định, như `node`, `parentResource`, `topLevelResource`. Đây là tùy chọn hiển thị; chúng không đặt lịch Pod lên node hay đổi thứ tự sync. [UI Customization](https://argo-cd.readthedocs.io/en/stable/operator-manual/ui-customization/)

Ví dụ dùng Pods view và nhóm theo node:

```yaml
metadata:
  annotations:
    pref.argocd.argoproj.io/default-view: "pods"
    pref.argocd.argoproj.io/default-pod-sort: "node"
```

Chọn chế độ phục vụ công việc phổ biến của nhóm. Cây resource dễ xem quan hệ tài nguyên; Pods view hữu ích khi đọc tình trạng Pod. Người vận hành vẫn cần xem sync, health và message thay vì chỉ dựa vào cách bố trí giao diện.

### 6.3. Thông báo riêng của Application khi phiên bản hỗ trợ

Tài liệu hiện hành có cơ chế Application Notice dùng annotations trên Application:

```yaml
metadata:
  annotations:
    notice.argocd.argoproj.io/content: "Ứng dụng lab; xem runbook trước khi thay đổi cấu hình."
    notice.argocd.argoproj.io/severity: "info"
    notice.argocd.argoproj.io/url: "https://docs.example.com/runbooks/first-web"
```

Thông báo có thể hiển thị tại trang chi tiết và biểu tượng trong danh sách ứng dụng. Các mức `info`, `warning`, `critical` mô tả kiểu thông báo; chúng không thay thế health status và không tự chặn sync. Hãy kiểm tra tài liệu của phiên bản đang cài trước khi dùng vì phiên bản UI cũ có thể chưa hỗ trợ. Xóa hoặc cập nhật thông báo khi ngữ cảnh không còn đúng. [Application Notice](https://argo-cd.readthedocs.io/en/stable/user-guide/application-notice/)

Đoạn notice là tùy chọn mở rộng; lab cơ bản dưới đây không phụ thuộc tính năng này.

## 7. Metadata không tự lan từ Application xuống workload

Ba vị trí sau thuộc ba đối tượng/phạm vi khác nhau:

| Vị trí khai báo | Nơi metadata được áp dụng |
| --- | --- |
| `Application.metadata.labels` | Object Application |
| `Deployment.metadata.labels` | Object Deployment được nguồn tạo ra |
| `Deployment.spec.template.metadata.labels` | Pod template dùng để tạo các Pod |

Ví dụ thêm `training.example.com/team: platform` trên Application chỉ giúp chọn Application theo nhãn. Muốn lọc Pod theo team, cần quản lý nhãn ở Pod template của workload qua manifest hoặc bộ render phù hợp. Thêm vào metadata Deployment cũng chưa mặc nhiên thêm vào Pod template.

Với Helm, tìm values mà chart hỗ trợ hoặc template thích hợp; với Kustomize, chọn cơ chế labels/annotations và phạm vi biến đổi được cấu hình. Luôn xem đầu ra render. Không tự giả định tất cả nhãn chung đều phải thêm vào selector của Service/Deployment, vì selector ảnh hưởng tới việc chọn workload và một số selector không cho đổi sau khi tạo.

Một thay đổi annotation hiển thị trên Application thường không phải yêu cầu rollout workload. Nhưng thay đổi trong Pod template có thể dẫn tới tạo Pod mới, còn các controller khác có thể theo dõi nhãn để thực hiện hành động. Khi review metadata, cần biết nó nằm ở object nào và ai đang đọc key đó.

## 8. Tách nhãn phân loại khỏi metadata tracking

Argo CD cần xác định resource nào thuộc ứng dụng nào. Cơ chế có thể dùng annotation `argocd.argoproj.io/tracking-id`, label hoặc tổ hợp annotation và label tùy cấu hình instance. `app.kubernetes.io/instance` có thể được dùng cho tracking trong chế độ label; tổ chức cũng có thể cấu hình key khác.

Vì vậy, không tự sửa hoặc xóa tracking-id và các key tracking với mục đích “dọn nhãn”. Không sao chép nguyên tracking metadata từ resource của ứng dụng khác sang workload mới. Một thay đổi ở đây có thể ảnh hưởng việc nhận diện, đối chiếu và prune tài nguyên. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/)

Để ghi team/môi trường, dùng key phân loại riêng như trong lab. Nếu cần đổi cơ chế tracking, đó là việc cấu hình và chuyển đổi được quản trị ở cấp instance, cần quy trình riêng; bài này chỉ quản lý metadata do đội ứng dụng sở hữu.

## 9. Quản lý từ nguồn khai báo đúng

### 9.1. Application được quản lý trực tiếp hoặc từ Git

Nếu manifest Application nằm trong Git và được một Application cấp trên quản lý, sửa labels, annotations và info ở file nguồn rồi review thay đổi. Application con có nguồn workload riêng không có nghĩa metadata của chính Application đó nằm trong cùng thư mục workload.

Nếu là lab quản lý Application trực tiếp, có thể sửa file đã tạo rồi apply lại. Không lấy toàn bộ bản xuất live với `uid`, `resourceVersion`, `managedFields`, `status` làm file khai báo mới chỉ để đổi một label.

Lệnh `kubectl label` hoặc `kubectl annotate` có thể hữu ích cho một thay đổi trực tiếp có chủ đích. Tuy nhiên, thay đổi trực tiếp cần được phản ánh ở nguồn quản lý nếu muốn giữ lâu dài. Khi key bất ngờ quay về giá trị cũ, hãy tìm controller hoặc nguồn khai báo đang sở hữu nó trước khi ghi đè thêm lần nữa.

### 9.2. Application được ApplicationSet sinh ra

Metadata muốn áp dụng cho các Application được sinh thường nằm trong `spec.template.metadata` hoặc template của generator, không chỉ ở `metadata` của chính object ApplicationSet. Sửa trực tiếp một Application con có thể bị controller đưa về cấu hình từ template.

ApplicationSet có cơ chế `preservedFields` để giữ một số labels/annotations theo thiết kế. Không giả định mọi key sửa ngoài template đều được giữ lại; hãy xem cấu hình preservation và các trường được controller quản lý. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)

Nếu team muốn một key do công cụ khác cập nhật, hãy thỏa thuận ai sở hữu key và cách bảo toàn nó. Tránh hai controller liên tục ghi đè cùng một metadata field.

## 10. Lab: thêm metadata và kiểm tra điều người vận hành nhìn thấy

### 10.1. Chuẩn bị Application lab

Giả sử Argo CD ở namespace `argocd`, namespace workload `gitops-demo` đã có, repository của bạn có `apps/first-web` trên nhánh `main`, project `default` cho phép nguồn/đích và Argo CD có quyền cần thiết. URL `your-org` cần thay. Dùng một Application lab mới hoặc sửa file nguồn hiện có sau khi đối chiếu các trường khác.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: first-web
  namespace: argocd
  labels:
    training.example.com/team: platform
    training.example.com/environment: lab
    app.kubernetes.io/name: first-web
    app.kubernetes.io/part-of: learning-platform
  annotations:
    training.example.com/description: "Ứng dụng thực hành metadata trong Argo CD."
    link.argocd.argoproj.io/runbook: "https://docs.example.com/runbooks/first-web"
    pref.argocd.argoproj.io/default-view: "tree"
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/first-web
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
  info:
    - name: "Đơn vị vận hành"
      value: "Platform"
    - name: "Môi trường"
      value: "Lab dùng cho bài thực hành GitOps"
```

Đây là Application manual, không bật automated sync. Thay URL runbook bằng một trang thật để kiểm tra liên kết. Với Application hiện có, không chép đè source, destination hoặc policy đang dùng chỉ để áp dụng các trường metadata của ví dụ. Cấu trúc `info` và các trường Application được mô tả trong [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### 10.2. Lưu và đọc lại metadata

Nếu lab quản lý trực tiếp bằng file `first-web-application.yaml`, chạy trên context cluster cài Argo CD:

```bash
kubectl config current-context
kubectl apply --dry-run=server -f first-web-application.yaml
kubectl apply -f first-web-application.yaml
kubectl -n argocd get application first-web --show-labels
kubectl -n argocd get application first-web -o yaml
```

Nếu Application do Git/ApplicationSet quản lý, thực hiện thay đổi tại nguồn tương ứng rồi đọc lại object live. Không áp dụng song song một bản cấu hình trực tiếp để cạnh tranh với controller đang quản lý.

Kiểm tra các điểm: nhãn được lưu đúng dạng chuỗi; annotation giữ đúng URL; `spec.info` là danh sách đúng cấu trúc; source/destination/policy không bị đổi ngoài ý định. API chấp nhận file chưa chứng minh URL runbook tồn tại hoặc UI hỗ trợ mọi annotation tùy chọn.

### 10.3. Kiểm tra truy vấn và UI

```bash
argocd app list --app-namespace argocd -l 'training.example.com/team=platform,training.example.com/environment=lab'
argocd app get first-web --app-namespace argocd -o yaml
```

Trong UI, mở đúng Application `argocd/first-web`, xem nhãn và thông tin bổ sung trong phần chi tiết, kiểm tra chế độ xem mặc định và liên kết runbook ở vị trí resource tương ứng. Bấm liên kết để xác nhận tới đúng tài liệu và người dùng có quyền đọc trang đó.

Không cần sync workload chỉ để kiểm chứng một thay đổi hiển thị đã được ghi trực tiếp trên Application. Nếu metadata nằm trong file Application mà một ứng dụng cấp trên quản lý, vẫn cần quy trình sync của cấp quản lý đó để cập nhật object Application. Hãy phân biệt operation cập nhật Application với operation triển khai workload của nó.

### 10.4. Chỉnh sửa và gỡ dữ liệu theo vòng đời

Thử sửa mô tả hoặc bổ sung một mục info ở nguồn lab, lưu lại rồi xác nhận UI cập nhật. Khi gỡ một key, loại bỏ nó khỏi nguồn đang quản lý và kiểm tra object live; không giả định apply một file thiếu key sẽ xóa mọi key từng được công cụ khác tạo ra.

Gỡ thông báo bảo trì khi hết thời gian, cập nhật link khi tài liệu đổi vị trí và thay team khi bàn giao trách nhiệm. Những trường “chỉ để hiển thị” vẫn cần người sở hữu, nếu không chúng dễ trở thành thông tin lỗi thời vào đúng lúc xử lý sự cố.

## 11. Khoanh vùng các lỗi thường gặp

| Dấu hiệu | Hướng kiểm tra |
| --- | --- |
| API từ chối label | Độ dài/ký tự, kiểu chuỗi, URL hoặc mô tả dài đặt sai chỗ |
| API từ chối annotation | Giá trị bị YAML hiểu thành boolean/số hoặc map/list |
| Selector không thấy Application | Namespace, instance, quyền xem, key/value và cách ghép điều kiện |
| Không thấy dòng info | Vị trí `spec.info`, cấu trúc danh sách và object live |
| Link không xuất hiện như mong đợi | Đúng prefix, URL, object gắn annotation và phiên bản UI |
| Link mở trang sai hoặc không truy cập được | URL hiện tại, đăng nhập và quyền ở hệ thống bên ngoài |
| Annotation thay đổi rồi quay về | Git, ApplicationSet, công cụ khác hoặc preservation đang quản lý key |
| Không thấy team label trên Pod | Nhãn được đặt ở Application, Deployment hay Pod template |
| Tài nguyên bỗng thay đổi việc tracking | Có ai sửa tracking-id hoặc instance label đang được dùng không |

Sau bài này, bạn nên tạo được một bộ metadata nhỏ mà người vận hành có thể tin cậy: labels để tìm đúng tập Application, info để đọc ngữ cảnh, links để mở đúng nguồn hỗ trợ và các key có người chịu trách nhiệm cập nhật. Đồng thời, bạn cần chỉ ra được mỗi trường nằm trên object nào và có công cụ nào diễn giải nó thành hành vi vận hành hay không.
