# So sánh kết quả kustomize build cục bộ với manifest Argo CD sinh ra

## Mục tiêu bài học

Sau bài này, bạn có thể thu thập đầu ra build local và manifest mong muốn của Application, so sánh theo tài nguyên, rồi giải thích khác biệt bằng revision, path, override và môi trường công cụ. Bạn cũng sẽ phân biệt khác biệt render với drift của cluster.

Bài thuộc chương **Kustomize** của module `DEVOPS_ARGO_CD`. Mục tiêu là tái hiện một phép build có thể kiểm chứng, không chỉnh YAML hoặc bỏ qua field chỉ để hai đầu ra trông giống nhau.

## 1. Cùng repository chưa chắc là cùng phép build

Lệnh local thường có dạng:

```bash
kustomize build apps/catalog/overlays/lab
```

Argo CD có thể đang dùng cùng đường dẫn nhưng khác commit, có thêm `source.kustomize`, chọn một binary khác hoặc có build options do nền tảng quản lý. Vì vậy, hai kết quả khác nhau có thể đều phản ánh đúng những đầu vào khác nhau.

Có thể mô tả phép build:

```text
Kết quả = source cụ thể
        + điểm build
        + override Application
        + công cụ/options
        + những đầu vào bên ngoài liên quan
```

Trước khi kết luận lỗi Kustomize hay lỗi Argo CD, hãy xác nhận từng phần. Việc người vận hành đang mở đúng repository trên laptop mới chỉ đáp ứng một điều kiện.

## 2. Chọn đúng hai đầu ra để so

Có ba loại dữ liệu dễ bị trộn:

| Dữ liệu | Nguồn quan sát | Câu hỏi |
| --- | --- | --- |
| Build local | kustomize build hoặc kubectl kustomize | Checkout local sinh gì? |
| Manifest target của Application | argocd app manifests | Argo CD sinh desired gì? |
| Tài nguyên live | Kubernetes API hoặc chế độ source live | Cluster hiện có gì? |

Bài tập chính là so hai dòng đầu. Nếu lấy live làm đối chứng, bạn đang thêm các yếu tố như default API, metadata runtime, controller và thay đổi trực tiếp trên cluster.

```mermaid
flowchart TD
    L[Source local và công cụ local] --> B[Manifest local]
    A[Source/override của Application] --> R[Manifest target Argo CD]
    B --> C[Đối chiếu phép build]
    R --> C
    R --> D[Đối chiếu desired với live]
    K[Trạng thái cluster] --> D
```

`argocd app diff` chủ yếu trả lời target khác live thế nào, không thay trực tiếp phép so hai file render local và target.

## 3. Thu thập source và override của Application

Bắt đầu bằng các lệnh đọc:

```bash
argocd app get catalog-compare-lab --refresh
argocd app get catalog-compare-lab -o yaml
argocd app get catalog-compare-lab --show-params
```

Ghi nhận tối thiểu:

- repoURL, targetRevision và commit thực tế được resolve.
- path và công cụ sinh manifest đang được dùng.
- Khối source.kustomize, gồm namespace, tên, image, replica hoặc patch liên quan.
- Destination và những cấu hình bổ sung ảnh hưởng build.
- Application đơn nguồn hay nhiều nguồn.

Command Reference phân biệt refresh dữ liệu Application với hard refresh bao gồm cache manifest. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Không lấy một tên nhánh làm bằng chứng hai bên có cùng commit. Nếu Application theo main đã tiến tới B nhưng laptop còn ở A, cần thống nhất revision trước khi phân tích diff template.

## 4. Kiểm tra checkout local, kể cả file chưa commit

Trong repository local:

```bash
git rev-parse HEAD
git status --short
git diff -- apps/catalog
```

Status giúp nhận diện thay đổi staged/unstaged và file chưa được theo dõi theo cấu hình hiển thị. [git status](https://git-scm.com/docs/git-status).

Một file patch local chưa commit vẫn có thể được Kustomize đọc. Ngược lại, Argo CD chỉ đọc nội dung nguồn tại revision nó lấy được cùng các override được hỗ trợ, không biết working tree trên laptop.

Khi cần tái hiện một commit cụ thể, dùng một checkout riêng hoặc cơ chế làm việc của đội; giữ nguyên công việc chưa commit đang có. Bài không yêu cầu reset hoặc xóa thay đổi để có một workspace sạch.

Đối chiếu luôn chữ hoa/thường và đường dẫn tương đối. Cấu trúc có thể hoạt động trên một filesystem nhưng không tương đương với môi trường Linux trong repo-server nếu file reference viết sai case.

## 5. Xác nhận đúng điểm build

Ví dụ cấu trúc:

```text
apps/catalog/
├── base/
│   ├── kustomization.yaml
│   └── configmap.yaml
└── overlays/lab/
    └── kustomization.yaml
```

Nếu Application trỏ tới overlay, lệnh local cũng phải build overlay:

```bash
kustomize build apps/catalog/overlays/lab
```

Build base thay vì overlay có thể bỏ namespace, patch hoặc phép đổi tên. Đó là khác đầu vào, không phải công cụ thực hiện sai cùng một cấu hình.

Các file resources, patches, envs, generator input và component được tham chiếu cũng phải tương ứng. Đường dẫn được giải theo cấu hình Kustomize, không theo một thư mục bất kỳ mà người vận hành đang nghĩ tới.

Argo CD hỗ trợ nhận diện Kustomize ở thư mục chứa file Kustomization tương ứng; kiểm tra tool block nếu nó bị ép sang một công cụ khác. [Kustomize source](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

## 6. Đối chiếu binary và build options

Local có thể dùng Kustomize độc lập hoặc bản tích hợp trong kubectl:

```bash
kustomize version
kubectl version --client -o yaml
```

Ghi lại công cụ thực sự dùng cho phép build, không chỉ phiên bản Kubernetes server. Lệnh kubectl kustomize tạo manifest từ kustomization tại thư mục được chọn; nó không phải lệnh apply. [kubectl kustomize](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_kustomize/).

Về phía Argo CD, kiểm tra phiên bản đã được chọn trong Application và binary/options thực tế của cài đặt. Tài liệu cho phép quản trị viên đăng ký thêm Kustomize versions và cấu hình build options chung hoặc theo version. [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

`argocd version` không tự là bằng chứng rằng Kustomize local bằng binary đang render. Nếu cần thông tin mặc định chưa hiển thị ở Application, đối chiếu cấu hình cài đặt hoặc người quản lý nền tảng.

Không đổi build options toàn hệ thống hoặc tắt giới hạn đọc chỉ để một bài local chạy được. Trước tiên xác định khác biệt nào thực sự cần và phạm vi tác động của việc đổi.

## 7. source.kustomize là một phần của đầu vào

Ví dụ:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: apps/catalog/overlays/lab
  kustomize:
    nameSuffix: -argo
    commonAnnotations:
      example.com/render-input: application
```

Một lệnh `kustomize build` trực tiếp từ Git không tự biết khối này trong Application. Bạn có thể thấy tên hoặc annotation khác dù cùng commit và cùng overlay.

Khi tái hiện, dùng bản sao/không gian preview để áp dụng những đầu vào tương ứng hoặc sử dụng cơ chế preview phù hợp của hệ thống. Không sửa nguồn production chỉ nhằm mô phỏng một override ở local.

Nếu có source override files theo cơ chế Argo CD, chúng cũng cần được xem xét. Những file hoặc giá trị do hệ thống hỗ trợ có thể tác động cấu hình source thực tế; chỉ đọc một bản Application cũ trong tài liệu chưa đủ. [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/).

Cấu hình nên có nơi sở hữu rõ ràng. Khi nhiều lớp cùng đặt một giá trị, hãy xác minh quy tắc của phiên bản đang dùng và đọc kết quả cuối cùng.

## 8. Xuất hai kết quả với phạm vi rõ ràng

Chuẩn bị thư mục `review` trong môi trường kiểm tra. Với source đơn:

```bash
kustomize build apps/catalog/overlays/lab > review/local.yaml
argocd app manifests catalog-compare-lab --source git > review/argocd-target.yaml
```

Trong CLI, `--source git` chọn manifest target được sinh từ nguồn, khác `--source live`; tên tùy chọn không có nghĩa lệnh chỉ dành cho source kiểu Git trong mọi trường hợp. Command Reference cũng hỗ trợ chọn revision cụ thể khi cần. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Hãy bảo đảm hai lệnh thành công và file chứa manifest, không phải file rỗng hoặc thông báo lỗi bị trộn vào stdout. Khi source đang di chuyển, ghi revision quan sát hoặc chọn revision cụ thể bằng cơ chế hỗ trợ để tránh hai lần lấy ở hai thời điểm khác nhau.

Manifest có thể chứa Secret hoặc dữ liệu nội bộ. Lưu/chia sẻ file theo mức bảo vệ tương ứng, không tự đẩy đầu ra chưa kiểm tra lên Git hoặc dịch vụ diff bên ngoài.

Với multiple sources, target của Application có thể là kết quả tổng hợp. Phải biết đang đối chiếu một source riêng hay cả đầu ra đã kết hợp, không lấy một build local đơn lẻ làm đại diện cho mọi nguồn.

## 9. Diff dòng là bước đầu, so theo tài nguyên mới là kết luận

```bash
git diff --no-index -- review/local.yaml review/argocd-target.yaml
```

No-index so các đường dẫn trên filesystem. Mã thoát báo có khác biệt cần được phân biệt với lỗi sinh file hoặc lỗi công cụ. [git diff](https://git-scm.com/docs/git-diff).

Sau khi đọc diff, nhóm theo loại/group, namespace và name để trả lời:

1. Hai bên có cùng tập tài nguyên không?
2. Có tài nguyên cùng ý nghĩa nhưng đổi định danh không?
3. Cùng định danh thì spec/data/metadata nào khác?
4. Reference có còn trỏ đúng tài nguyên sau biến đổi tên không?

Định dạng, thứ tự key và thứ tự document có thể tạo nhiễu. Có thể dùng công cụ YAML phù hợp để xem cấu trúc, nhưng phải giữ được kiểu dữ liệu và những field có ý nghĩa.

Không xóa cả labels/annotations hoặc namespace khỏi hai đầu ra để có diff trống. Những field đó có thể quyết định selector, phạm vi tài nguyên, tracking hoặc cấu hình tích hợp.

## 10. Bài lab tạo một khác biệt có chủ đích

Chuẩn bị base trong repository thực hành.

File `apps/catalog/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  environment: lab
```

File `apps/catalog/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

File `apps/catalog/overlays/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: catalog-lab
namePrefix: lab-
```

Build local trực tiếp dự kiến sinh ConfigMap `lab-catalog-settings` trong namespace `catalog-lab`.

Sau đó chuẩn bị Application lab có source override như sau:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-compare-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog/overlays/lab
    kustomize:
      nameSuffix: -argo
      commonAnnotations:
        example.com/render-input: application
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Thay URL giả định bằng repository thật. Cần Argo CD hoạt động, project cho phép nguồn/đích, namespace lab đã chuẩn bị và không có bên khác quản lý cùng tài nguyên. Ví dụ chưa bật automated sync; bạn có thể quan sát manifest mà chưa áp dụng ConfigMap.

## 11. Giải thích diff của lab bằng đầu vào

Sau khi các file tồn tại ở revision Application dùng, đọc manifest target và so với local.

| Field | Local trực tiếp | Target có override Application |
| --- | --- | --- |
| Tên ConfigMap | lab-catalog-settings | lab-catalog-settings-argo |
| Namespace | catalog-lab | catalog-lab |
| data.environment | lab | lab |
| Annotation example.com/render-input | Không khai báo ở overlay | application |

Hai khác biệt là có chủ đích: suffix và annotation đến từ Application. Không sửa Kustomize hoặc tracking để làm mất chúng.

Để tái hiện local, tạo một bản sao preview của cấu trúc liên quan và bổ sung vào Kustomization ở điểm build:

```yaml
nameSuffix: -argo
commonAnnotations:
  example.com/render-input: application
```

Giữ namePrefix/namespace/resources tương ứng rồi build bản preview. Đây là mô phỏng riêng cho hai override của ví dụ; với những loại patch, label hoặc component khác, phải tái hiện hành vi cụ thể chứ không mặc định copy mọi field của Application vào Kustomization đều đúng.

Sau khi đầu vào tương đương, những field chức năng của ConfigMap phải giải thích được. Nếu còn khác, tiếp tục kiểm tra revision, công cụ và bước xử lý metadata thay vì chỉnh tay kết quả render.

## 12. Namespace, tracking và live metadata cần được đọc theo lớp

Một số khác biệt cần phân loại cẩn thận:

| Field/nhóm field | Nơi có thể tác động |
| --- | --- |
| namespace | Kustomization, source.kustomize, destination hoặc manifest đã khai báo |
| Labels/annotations do Application thêm | source.kustomize hoặc cấu hình tích hợp |
| Tracking annotation/label | Cơ chế theo dõi tài nguyên của Argo CD |
| uid, resourceVersion, status | Trạng thái runtime khi lấy tài nguyên live |
| Default hoặc field controller quản lý | Kubernetes API/controller ở cluster |

Không mặc định metadata tracking xuất hiện ở cùng một bước trong mọi đầu ra. Xác định bạn đang đọc source manifest, kết quả Argo CD trả về hay live resource rồi đối chiếu cơ chế của hệ thống. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Destination namespace không ghi đè mọi metadata.namespace đã được Kustomize sinh. Nếu local có namespace khác target, kiểm tra nguồn giá trị trước khi gọi đó là nhiễu.

Cũng đừng loại một nhãn vì tưởng chỉ để theo dõi nếu nó tham gia selector. Cần đọc field sử dụng nhãn và tài nguyên consumer thực tế.

## 13. Generator hash khác là dấu hiệu cần điều tra đầu vào

Với ConfigMap/Secret generator, hai bên có thể sinh tên hash khác. Khi gặp điều này, so dữ liệu generator và các đầu vào liên quan trước:

- File/env/literal có cùng nội dung không?
- Có file local chưa commit, khác newline hoặc key mapping không?
- Overlay có merge/replace hoặc override khác không?
- Generator options và công cụ có tương đương không?
- Resource reference ở đầu ra có trỏ đúng tên được sinh không?

Không thay hash thủ công hoặc tắt nameSuffixHash chỉ để hai file giống nhau. Tên hash là kết quả của phép build; cần hiểu nguyên nhân khác biệt và ảnh hưởng tới reference/rollout.

Với Secret, thực hiện đối chiếu qua kênh được phép và hạn chế lộ giá trị. Một bản diff được che hoặc công cụ bỏ qua Secret chưa chứng minh nội dung hai bên bằng nhau.

Nếu có remote base theo nhánh di động, commit repo chính giống nhau vẫn chưa chắc mọi đầu vào giống nhau. Xác định revision remote, mạng và credential mà mỗi môi trường thực sự dùng.

## 14. Refresh sau khi đã xác định đúng source

Khi đã kiểm tra source/đầu vào nhưng cần cập nhật quan sát:

```bash
argocd app get catalog-compare-lab --refresh
```

Nếu có căn cứ rằng cần làm mới cả cache manifest, có thể dùng:

```bash
argocd app get catalog-compare-lab --hard-refresh
```

Hard refresh không sửa một patch sai, cài plugin còn thiếu, cung cấp file chưa commit hoặc làm hai binary khác phiên bản trở thành giống nhau. Đọc lỗi generation nếu việc sinh manifest không thành công trước khi tiếp tục so file.

Không khởi động lại repo-server hoặc đổi cấu hình toàn hệ thống chỉ vì có diff local–target chưa được phân loại. Một khác biệt giải thích được bằng Application override thường không cần bất kỳ thay đổi hạ tầng nào.

## 15. Khi nào chuyển sang điều tra desired–live?

Sau khi đã giải thích được local và target, mới dùng phép so target–live để đánh giá trạng thái cluster:

```bash
argocd app diff catalog-compare-lab
```

Nếu target đúng nhưng live khác, các khả năng gồm chưa sync, operation thất bại, drift hoặc controller quản lý những field liên quan. Đó là một nhánh điều tra khác với “Kustomize build sai”.

| Kết quả | Bước tiếp theo |
| --- | --- |
| Local khác target vì đầu vào khác | Thống nhất hoặc ghi nhận khác biệt có chủ đích |
| Cùng đầu vào nhưng generation lỗi | Đọc lỗi, công cụ/options và dữ liệu nguồn |
| Local/target tương đương nhưng live khác | Kiểm tra sync, operation, quyền và controller |
| Desired/live khớp nhưng ứng dụng lỗi | Kiểm tra workload và chức năng ứng dụng |

Một ghi nhận điều tra hữu ích nêu rõ revision, path, công cụ, override, tài nguyên/field khác và nguyên nhân đã xác minh. Nếu còn chưa rõ, ghi câu hỏi cụ thể còn thiếu bằng chứng thay vì kết luận “Argo CD cache sai”.

## 16. Tự kiểm tra

Laptop build overlay lab tại commit A bằng kubectl. Argo CD theo main đã resolve commit B, dùng Kustomize được đăng ký riêng và có source.kustomize.nameSuffix. Người vận hành lấy ConfigMap live để so rồi thấy cả tên, annotation và resourceVersion khác.

Hãy đề xuất thứ tự điều tra:

1. Đâu là cặp đầu ra cần lấy để so phép build?
2. Cần thống nhất revision và path như thế nào?
3. Vì sao suffix của Application không tự có trong lệnh local?
4. Field nào có thể đến từ live runtime hoặc tracking?
5. Khi nào hard refresh có ý nghĩa và khi nào cần điều tra sync riêng?

Hoàn thành bài khi bạn giải thích được **hai phép build đã nhận đầu vào gì, khác ở tài nguyên/field nào và khác biệt đó được tạo ra ở lớp nào**. Kết quả so sánh khi đó là bằng chứng để sửa đúng nguồn, thay vì một danh sách dòng YAML khác nhau chưa có nguyên nhân.