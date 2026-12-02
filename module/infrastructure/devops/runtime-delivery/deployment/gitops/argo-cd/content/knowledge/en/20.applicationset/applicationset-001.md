# Bài toán sinh nhiều Application từ một khai báo

## Mục tiêu và tình huống mở đầu

Một Application của Argo CD mô tả nguồn triển khai, project, cluster đích và namespace cho một đơn vị quản lý. Khi cần triển khai cùng một thành phần tới nhiều môi trường hoặc nhiều cluster, người vận hành thường bắt đầu bằng cách sao chép Application rồi đổi tên, destination và một vài tham số.

Cách này dễ hiểu khi chỉ có hai bản. Khi số lượng tăng lên, những bản sao bắt đầu khác nhau ngoài ý định: một bản dùng revision cũ, một bản thiếu nhãn, một bản còn bật tự động sync trong khi các bản khác đã thay đổi. Công việc lặp lại nằm ở việc quản lý **tập Application**, trước cả việc quản lý Deployment hay Service.

ApplicationSet giải quyết bài toán này bằng cách kết hợp dữ liệu đầu vào với một template để tạo và duy trì nhiều Application. Nó phù hợp với phạm vi DEVOPS_ARGO_CD: dùng Git làm nguồn trạng thái mong muốn, triển khai Kubernetes theo GitOps và đối soát liên tục với cluster.

Sau bài học, người học có thể:

- Nhận biết khi nào cần ApplicationSet thay vì tiếp tục sao chép Application.
- Giải thích vai trò của generator, template và ApplicationSet controller.
- Phân biệt việc sinh Application với việc sync workload của từng Application.
- Viết một ApplicationSet đơn giản sinh hai Application.
- Theo dõi thay đổi của tập Application khi thêm, sửa hoặc bỏ dữ liệu đầu vào.
- Nhận diện rủi ro về định danh, số lượng, quyền và vòng đời.

Các kết quả trong phần lab là kỳ vọng để kiểm chứng trên môi trường của người học. Bài không khẳng định đã chạy các lệnh trên một cluster cụ thể.

## 1. Từ sao chép Application đến quản lý một tập

### 1.1. Phần giống nhau và phần thay đổi

Giả sử cần triển khai một cấu hình dùng chung tới môi trường dev và test:

| Thuộc tính | Dev | Test |
|---|---|---|
| Application name | `settings-dev` | `settings-test` |
| Project | `settings-lab` | `settings-lab` |
| Repository | Cùng repository | Cùng repository |
| Source path | `demo/config` | `demo/config` |
| Revision | `main` | `main` |
| Cluster | Cluster lab | Cluster lab |
| Namespace | `settings-dev` | `settings-test` |

Hai Application có nhiều trường giống nhau. Nếu sao chép YAML, người vận hành phải duy trì những trường chung ở nhiều nơi.

Với ApplicationSet:

- Phần chung trở thành template.
- Phần thay đổi trở thành các bộ tham số.
- Controller tính tập Application mong muốn và đối chiếu với các Application đang quản lý.

Đây không chỉ là cách rút ngắn YAML. Tập dữ liệu đầu vào còn định nghĩa **những Application nào cần tồn tại**.

### 1.2. Khi số lượng tăng

Nếu có 12 dịch vụ, 3 môi trường và 4 cluster, phép nhân lý thuyết tạo ra 144 tổ hợp. Trong thực tế, không phải tổ hợp nào cũng hợp lệ: có dịch vụ không chạy ở production hoặc cluster chỉ dành cho một nhóm.

ApplicationSet giúp mô tả quy tắc sinh tập này, nhưng quy tắc vẫn phải phản ánh đúng nhu cầu. Một generator lấy quá nhiều đầu vào có thể tạo ra nhiều Application hơn dự kiến.

Vì vậy, khi thiết kế cần trả lời trước:

~~~text
Đơn vị nào được lặp lại?
Mỗi Application đại diện cho dịch vụ, môi trường hay cluster nào?
Tổ hợp nào được phép?
Ai sở hữu danh sách đầu vào?
Điều gì xảy ra khi một phần tử biến mất?
~~~

Nếu chưa trả lời được, việc chuyển mọi thứ sang một template phức tạp có thể chỉ che đi sự khác biệt cần được quản lý rõ ràng.

### 1.3. Khi Application riêng vẫn phù hợp

Một số Application có vòng đời, nguồn và chính sách hoàn toàn khác nhau. Chúng có thể được quản lý độc lập nếu không có một quy tắc tập hợp hữu ích.

ApplicationSet phù hợp khi có phần chung đủ rõ và một nguồn dữ liệu đáng tin để xác định các thành viên. Không cần dùng nó cho mọi Application chỉ để tạo cấu trúc nhiều tầng.

Tài liệu giới thiệu ApplicationSet mô tả các trường hợp quản lý nhiều Application, nhiều repository hoặc nhiều cluster theo mẫu chung. [Giới thiệu ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

## 2. Mô hình generator, template và tập kết quả

### 2.1. Generator tạo bộ tham số

Generator xác định dữ liệu để điền vào template. Với List generator, dữ liệu được ghi trực tiếp:

~~~yaml
generators:
  - list:
      elements:
        - env: dev
          namespace: settings-dev
        - env: test
          namespace: settings-test
~~~

Có hai bộ tham số:

~~~text
Bộ 1: env=dev, namespace=settings-dev
Bộ 2: env=test, namespace=settings-test
~~~

Tên `env` và `namespace` trong ví dụ do người thiết kế chọn. Chúng không tự tạo môi trường hay namespace. Chỉ khi template sử dụng các giá trị đó thì chúng mới ảnh hưởng Application đầu ra.

List generator hỗ trợ các key/value phù hợp làm tham số; các cluster đích vẫn cần được Argo CD nhận biết và có kết nối trước. ApplicationSet không đăng ký cluster chỉ vì một URL có trong list. [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

### 2.2. Template mô tả một Application

Phần template gần giống metadata và spec của một Application:

~~~yaml
template:
  metadata:
    name: 'settings-{{.env}}'
  spec:
    project: settings-lab
    source:
      repoURL: https://github.com/example/argocd-appset-lab.git
      targetRevision: main
      path: demo/config
    destination:
      server: https://kubernetes.default.svc
      namespace: '{{.namespace}}'
~~~

Với bộ tham số dev, template sinh Application `settings-dev` có destination namespace `settings-dev`. Với bộ test, nó sinh `settings-test`.

Đường dẫn source, cluster và project đang được giữ cố định. Đây là một lựa chọn có chủ đích: người sửa dữ liệu môi trường chưa được trao quyền chọn project hoặc cluster khác.

### 2.3. Controller đối soát tập Application

Có thể mô tả ngắn gọn:

~~~text
Dữ liệu generator
        +
Template Application
        ↓
Tập Application mong muốn
        ↓
Đối chiếu với Application hiện có
        ↓
Tạo, cập nhật hoặc loại bỏ theo policy hiệu lực
~~~

Việc tạo, cập nhật và xóa phụ thuộc policy của controller và ApplicationSet. Không nên luôn diễn giải phép tính trên thành “mọi khác biệt đều bị xóa ngay”.

Dữ liệu được đọc lại khi nào còn phụ thuộc loại generator và cấu hình. List thay đổi cùng ApplicationSet; Git hoặc SCM có cơ chế đọc nguồn riêng. Không giả định mọi loại generator được cập nhật tức thì sau mỗi thay đổi bên ngoài.

### 2.4. Tên là định danh quan trọng

Một template tên tốt cần ổn định và đủ phân biệt các thành viên:

~~~text
<dịch vụ>-<môi trường>-<cluster>
~~~

Không phải ứng dụng nào cũng cần đủ ba phần, nhưng phải tránh trùng trong namespace chứa Application.

Hai đầu vào khác nhau tạo cùng tên không có nghĩa controller sẽ quản lý hai Application độc lập. Ngược lại, đổi thuật toán đặt tên có thể khiến tập mới có tên khác tập cũ, dẫn tới tạo mới và loại bỏ thay vì cập nhật tại chỗ.

Các hàm chuẩn hóa tên có ích khi dữ liệu nguồn không phù hợp quy tắc tên Kubernetes, nhưng chuẩn hóa có thể làm hai giá trị khác nhau thành cùng tên. Cần kiểm tra tính duy nhất sau khi render.

## 3. Hai vòng đối soát khác nhau

### 3.1. ApplicationSet controller quản lý Application

ApplicationSet controller chủ yếu duy trì các Application phù hợp với khai báo. Nó không trực tiếp thay thế application controller để áp dụng Deployment, Service hay ConfigMap vào cluster đích. [Cách ApplicationSet tương tác với Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

### 3.2. Argo CD xử lý source và workload của từng Application

Sau khi Application tồn tại, Argo CD đọc source của nó, render manifest bằng công cụ phù hợp rồi so sánh với tài nguyên live. Workload được áp dụng khi có sync theo cấu hình và quyền tương ứng.

~~~mermaid
flowchart TB
    A[ApplicationSet và dữ liệu generator] --> B[ApplicationSet controller]
    B --> C[Application dev]
    B --> D[Application test]
    C --> E[Argo CD đọc source và so sánh]
    D --> F[Argo CD đọc source và so sánh]
    E --> G[Sync vào namespace dev]
    F --> H[Sync vào namespace test]
~~~

Một ApplicationSet có thể sinh Application thành công trong khi Application đó lỗi repository, bị project chặn hoặc chưa được sync.

### 3.3. Ba trạng thái cần quan sát

| Câu hỏi | Đối tượng hoặc dữ liệu cần xem |
|---|---|
| Generator/template có tạo được tập mong muốn không? | ApplicationSet, conditions, events, controller log |
| Application đầu ra có cấu hình đúng không? | Spec, nhãn, owner reference của từng Application |
| Workload đã đồng bộ và hoạt động chưa? | Sync status, health, operation result và tài nguyên cluster |

Không dùng một trạng thái chung “ApplicationSet đã có” để kết luận mọi môi trường đã triển khai thành công.

ApplicationSet cũng không tự tạo một giao dịch nguyên tử trên tất cả Application. Một ứng dụng thành công không bắt buộc ứng dụng khác phải thành công hoặc cùng rollback. Những chiến lược triển khai theo nhóm cần cơ chế và cấu hình riêng.

## 4. Phân biệt các công cụ liên quan

| Khái niệm | Quản lý hoặc tạo ra gì? | Vai trò trong bài toán |
|---|---|---|
| Application | Một cấu hình nguồn và đích triển khai | Đơn vị so sánh và sync workload |
| ApplicationSet | Một tập Application | Quản lý các thành viên theo dữ liệu và template |
| AppProject | Ràng buộc nguồn, đích, tài nguyên và quyền project | Giới hạn phạm vi Application được làm |
| Helm | Render chart thành manifest | Tạo Deployment, Service hoặc tài nguyên khác từ chart |
| Kustomize | Kết hợp và biến đổi manifest | Quản lý base/overlay ở tầng workload |
| App of Apps | Application triển khai các Application con từ source | Một mô hình khai báo quản lý cấu trúc Application |

ApplicationSet không thay Helm hoặc Kustomize. Mỗi Application sinh ra có thể dùng Helm, Kustomize hoặc YAML thuần như một Application bình thường.

Một chart cũng có thể render Application CR. Khi đó cần hiểu rõ ai quản lý từng tầng, tránh để hai cơ chế cùng duy trì một Application.

AppProject cũng không được ApplicationSet tự tạo chỉ vì template ghi tên project. Project phải tồn tại và cho phép cấu hình nguồn, đích cùng tài nguyên cần thiết.

## 5. Chọn nguồn dữ liệu generator

Ở mức nhập môn, có thể phân loại nhu cầu như sau:

| Nhu cầu | Loại đầu vào thường phù hợp |
|---|---|
| Danh sách môi trường nhỏ, rõ ràng | List |
| Cluster đã đăng ký và được chọn theo metadata | Cluster generator |
| Thư mục hoặc file trong Git xác định ứng dụng | Git generator |
| Kết hợp các chiều dữ liệu | Matrix hoặc cơ chế kết hợp phù hợp |
| Môi trường preview theo PR | Pull Request generator |
| Phát hiện repository từ SCM | SCM Provider generator |

Các generator có khả năng và giới hạn riêng; không cần học tất cả trước khi làm được bài toán cơ bản. Bắt đầu bằng List giúp nhìn rõ mối quan hệ giữa mỗi bộ tham số và một Application đầu ra. [Danh mục generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

Khi chuyển sang nguồn động, phải bổ sung câu hỏi về lỗi truy cập, số lượng đầu vào, dữ liệu không hợp lệ và quyền sửa nguồn. Một selector quá rộng có thể có tác động tương tự việc thêm nhiều dòng List cùng lúc.

## 6. Go template và hợp đồng dữ liệu

### 6.1. Bật cách template một cách rõ ràng

Bài dùng:

~~~yaml
goTemplate: true
goTemplateOptions:
  - missingkey=error
~~~

Cú pháp tham chiếu key có dấu chấm, như `{{.env}}`. Không trộn cú pháp ví dụ cũ với Go template mà không đối chiếu cấu hình.

`missingkey=error` giúp phát hiện việc template truy cập key không tồn tại thay vì âm thầm sinh một giá trị không như mong muốn. Đây là một kiểm tra hợp đồng dữ liệu hữu ích; nó không thay toàn bộ việc validate giá trị hay kiểm tra quyền.

### 6.2. Không phải mọi field đều được template như nhau

Go template của ApplicationSet được áp dụng theo cơ chế của tính năng, đặc biệt có giới hạn với kiểu field và phạm vi biểu thức. Không nên nghĩ rằng có thể đặt một chuỗi template vào mọi boolean, object hay cấu trúc rồi YAML sẽ tự đổi kiểu.

Ở bài nhập môn, giữ các trường boolean và chính sách chung dưới dạng giá trị YAML cố định; chỉ template các trường chuỗi đơn giản. Khi cần template nâng cao hoặc patch, đọc giới hạn theo phiên bản. [Go template của ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### 6.3. Dữ liệu cần có ý nghĩa rõ ràng

Hợp đồng đầu vào của lab:

~~~text
env:
  Chuỗi ổn định để tạo tên Application và nhãn.
  Không trùng giữa các phần tử.

namespace:
  Namespace đích đã được chuẩn bị.
  Phải thuộc destination của project settings-lab.
~~~

Giữ project và repository cố định giúp người đọc thấy phần nào là tham số nghiệp vụ, phần nào là ranh giới do nền tảng kiểm soát.

Nếu sau này thêm `revision` vào dữ liệu, phải xác định ai được chọn revision và quy tắc phát hành. Thêm key vào generator là một quyết định thiết kế, không chỉ thao tác giảm lặp.

## 7. Lab: một khai báo sinh hai Application

### 7.1. Điều kiện trước khi bắt đầu

Chuẩn bị một cluster lab, Argo CD có ApplicationSet controller hoạt động và quyền quản trị lab phù hợp. Ví dụ đặt các CR trong namespace `argocd` theo cài đặt thông thường; nếu hệ thống đổi namespace hoặc bật tính năng khác, điều chỉnh có chủ đích.

Cần:

- Kubernetes context `platform-lab` chỉ tới cluster lab.
- Argo CD context `lab` đã đăng nhập đúng server.
- Repository mà Argo CD đọc được.
- Nhánh `main` và path `demo/config` chứa YAML mẫu.
- Hai namespace `settings-dev` và `settings-test` chưa chứa tài nguyên trùng tên của bài.
- Không dùng dữ liệu thật hoặc tự động hóa production trong lab.

URL `https://github.com/example/argocd-appset-lab.git` là placeholder. Thay bằng repository thật ở cả AppProject và ApplicationSet trước khi chạy. Nếu repository riêng tư, đăng ký credential đọc theo cơ chế của môi trường; không đưa token vào YAML.

### 7.2. Chuẩn bị manifest workload trong Git

Đặt file `demo/config/configmap.yaml` trong repository:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  message: "hello-from-applicationset"
  lesson: "one-template-many-applications"
~~~

File cố ý không ghi namespace. Trong lab này, mỗi Application dùng destination namespace của nó để áp dụng ConfigMap.

Cùng một tên `demo-settings` có thể tồn tại ở hai namespace khác nhau. Nếu cả hai Application cùng chỉ tới một namespace, chúng có thể tranh quyền quản lý cùng một tài nguyên; ApplicationSet không tự tách workload chỉ vì tên Application khác nhau.

Commit nội dung vào revision mà template sẽ theo dõi. Kiểm tra repository/path đọc được trước khi điều tra ApplicationSet nếu có lỗi source.

### 7.3. Chuẩn bị namespace và project

Tạo hai namespace dùng một lần cho lab:

~~~bash
kubectl --context platform-lab create namespace settings-dev

kubectl --context platform-lab create namespace settings-test
~~~

Nếu namespace đã tồn tại, xác minh nó thuộc lab và không có tài nguyên trùng thay vì xóa để chạy lại.

Lưu `settings-project.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: settings-lab
  namespace: argocd
spec:
  description: ApplicationSet introductory lab
  sourceRepos:
    - https://github.com/example/argocd-appset-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: settings-dev
    - server: https://kubernetes.default.svc
      namespace: settings-test
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Sau khi thay URL, áp dụng trên lab:

~~~bash
kubectl --context platform-lab apply -f settings-project.yaml
~~~

Project chỉ cho phép ConfigMap ở hai namespace cụ thể. Nó không cho phép tạo namespace hoặc các tài nguyên cluster-scoped. Đây là lý do namespace được chuẩn bị riêng.

Nếu Argo CD không thể quản lý cluster nội bộ trong cấu hình hiện có, phải đăng ký hoặc sửa kết nối lab phù hợp trước. Việc ghi server URL không tạo credential mới.

### 7.4. Khai báo ApplicationSet

Lưu `settings-fleet.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: settings-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: settings-dev
          - env: test
            namespace: settings-test
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'settings-{{.env}}'
      labels:
        app.kubernetes.io/part-of: settings-fleet
        lab.example.com/environment: '{{.env}}'
    spec:
      project: settings-lab
      source:
        repoURL: https://github.com/example/argocd-appset-lab.git
        targetRevision: main
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

Điểm cần đọc kỹ:

- `generators` có hai phần tử List.
- `template.metadata.name` tạo hai định danh Application.
- Các Application được controller tạo trong phạm vi namespace quản lý của lab.
- `template.spec.destination.namespace` chọn namespace workload.
- Chưa có child automatic sync nên có thể quan sát Application trước khi tạo ConfigMap.
- `spec.syncPolicy.preserveResourcesOnDeletion` ở tầng ApplicationSet phục vụ lựa chọn vòng đời của lab; nó không có nghĩa tắt mọi kiểu xóa hoặc prune.

Tài liệu đặc tả liệt kê cấu trúc và các trường ApplicationSet. [ApplicationSet specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

### 7.5. Xem trước tập Application

Nếu phiên bản hỗ trợ, dùng lệnh generate:

~~~bash
argocd appset generate settings-fleet.yaml --argocd-context lab -o yaml
~~~

Đọc đầu ra trước khi áp dụng, chú ý:

~~~text
Số lượng: 2
Tên: settings-dev, settings-test
Project: settings-lab
Repository và revision: đúng nguồn lab
Namespace đích: settings-dev, settings-test
Không có đích quản trị hoặc Application ngoài dự kiến
~~~

Không gọi đây là một renderer offline thuần túy; lệnh có thể sử dụng kết nối, quyền và dịch vụ Argo CD theo cách triển khai của phiên bản. Nếu lỗi kết nối hoặc quyền, chưa thể kết luận template sai. [Tham chiếu appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Preview không triển khai workload và không chứng minh namespace/project/cluster sẽ cho phép toàn bộ thao tác thực tế. Nó là bước kiểm tra hình dạng đầu ra.

### 7.6. Áp dụng và quan sát Application

~~~bash
kubectl --context platform-lab apply -f settings-fleet.yaml

kubectl --context platform-lab -n argocd get applicationset settings-fleet -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=settings-fleet

kubectl --context platform-lab -n argocd get application settings-dev -o yaml

kubectl --context platform-lab -n argocd get application settings-test -o yaml
~~~

Không cần áp dụng riêng hai Application đầu ra. Controller mới là chủ thể duy trì chúng từ ApplicationSet.

Đối chiếu owner reference, tên, nhãn và spec. Kỳ vọng có hai Application, mỗi ứng dụng giữ đúng destination. Những field như status và metadata do hệ thống quản lý không cần giống nguyên văn preview.

Tại thời điểm này, ConfigMap có thể chưa tồn tại vì bài chưa bật auto-sync:

~~~bash
kubectl --context platform-lab -n settings-dev get configmap demo-settings

kubectl --context platform-lab -n settings-test get configmap demo-settings
~~~

Nếu chưa có, điều đó không tự nói ApplicationSet thất bại. Cần xem các Application đã được sinh và nguồn có được so sánh thành công chưa.

### 7.7. Sync từng Application

Đối chiếu diff và trạng thái trước khi sync:

~~~bash
argocd app get settings-dev --argocd-context lab

argocd app diff settings-dev --argocd-context lab

argocd app sync settings-dev --argocd-context lab

argocd app sync settings-test --argocd-context lab
~~~

Sau đó xác minh hai ConfigMap:

~~~bash
kubectl --context platform-lab -n settings-dev get configmap demo-settings -o yaml

kubectl --context platform-lab -n settings-test get configmap demo-settings -o yaml
~~~

Kỳ vọng mỗi namespace có một ConfigMap mang dữ liệu mẫu. Source giống nhau không buộc tài nguyên live trở thành một đối tượng dùng chung; namespace tách chúng thành hai định danh Kubernetes khác nhau.

Với ConfigMap, trạng thái health có thể không giống một workload cần rollout. Trong bài này, kiểm tra nội dung và sync status là bằng chứng chính, không chờ một Deployment Ready vốn không có trong source.

## 8. Thử thay đổi để hiểu quyền sở hữu

### 8.1. Thay template chung

Thêm một nhãn trong `template.metadata.labels`:

~~~yaml
lab.example.com/cohort: introductory
~~~

Áp dụng lại ApplicationSet và quan sát cả hai Application được cập nhật nếu policy hiệu lực cho phép update.

Nhãn nằm ở metadata của Application. Nó không tự được chép vào ConfigMap workload. Muốn đổi nhãn ConfigMap phải sửa source workload hoặc cơ chế render của Application.

Đây là một cách phân biệt thay đổi tầng quản lý ứng dụng và thay đổi tầng tài nguyên triển khai.

### 8.2. Thay nội dung workload trong Git

Sửa `data.message` của ConfigMap ở source rồi commit vào `main`. Spec Application có thể không thay đổi vì nó vẫn trỏ tới cùng repo, revision và path, nhưng Argo CD có thể phát hiện trạng thái mong muốn mới.

Khi chưa bật auto-sync, cần sync theo chính sách để áp dụng giá trị mới. ApplicationSet không cần thêm một phần tử generator chỉ vì nội dung source được cập nhật.

### 8.3. Sửa trực tiếp Application con

Trong lab, nếu sửa một field do template quản lý trên `settings-dev`, ApplicationSet controller thường sẽ đưa nó trở lại cấu hình mong muốn khi reconciliation và update được phép.

Do đó, nơi sửa lâu dài là template hoặc dữ liệu generator, không phải output. Các tính năng cho phép bỏ qua một số khác biệt hoặc hạn chế update có thể thay hành vi này, nhưng phải được thiết kế rõ. [Kiểm soát sửa đổi Application được quản lý](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Không biến việc sửa con rồi thấy bị ghi lại thành lý do tắt controller. Trước hết xác định nguồn sở hữu field đó.

### 8.4. Thêm một môi trường

Để thêm `stage`, không chỉ thêm một dòng List. Trong lab này còn phải:

1. Chuẩn bị namespace `settings-stage`.
2. Review và mở rộng AppProject cho destination mới.
3. Thêm phần tử `env: stage` với namespace tương ứng.
4. Preview số lượng và tên Application.
5. Áp dụng rồi quan sát Application mới.
6. Sync workload theo policy.

Nếu chỉ thêm phần tử mà project chưa cho destination, Application có thể được sinh nhưng việc triển khai không hợp lệ. Kết quả đó minh họa hai vòng kiểm soát, không phải generator tự quản lý quyền project.

## 9. Tách hai loại syncPolicy

Có hai vị trí dễ bị nhầm:

~~~yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    spec:
      syncPolicy:
        automated:
          prune: false
          selfHeal: false
~~~

| Vị trí | Phạm vi |
|---|---|
| `ApplicationSet.spec.syncPolicy` | Hành vi quản lý Application và lựa chọn vòng đời liên quan |
| `ApplicationSet.spec.template.spec.syncPolicy` | Policy được đưa vào từng Application con để quản lý workload |

Trong manifest lab chính, phần auto-sync của child được bỏ trống. Nếu bổ sung, phải hiểu việc tạo hoặc thay Application có thể dẫn tới workload tự thay đổi.

Tương tự, `applicationsSync: create-update` ở tầng ApplicationSet nói về quyền controller xóa Application do tập đầu ra thay đổi. Nó không đồng nghĩa `prune: false` của một Application con và không tự bảo vệ khỏi mọi đường xóa thông qua owner reference.

Controller có policy cấp toàn cục và cơ chế cho phép override theo từng ApplicationSet. Khi một field không có tác dụng như mong đợi, kiểm tra policy hiệu lực thay vì chỉ đọc YAML của một object.

Auto-sync, self-heal và prune của child là quyết định riêng cần review trước khi mở rộng quy mô. [Automated sync policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 10. Vòng đời: bỏ một dòng có thể là xóa một Application

### 10.1. Tập kết quả thay đổi

Nếu xóa phần tử test khỏi List, tập mong muốn chỉ còn `settings-dev`. Với policy cho phép delete, controller có thể xóa `settings-test` vì nó không còn thuộc tập được sinh.

Nếu đổi `env: test` thành `env: qa`, template tên tạo ra `settings-qa`. Đây có thể là thay thành viên, không phải đổi tên tại chỗ của cùng một tài nguyên Kubernetes.

Trước khi merge thay đổi, xem danh sách:

~~~text
Application mới được tạo:
Application được cập nhật:
Application không còn được sinh:
Destination mới:
Tài nguyên workload có thể bị ảnh hưởng:
~~~

Không coi việc xóa một dòng inventory là thay đổi dữ liệu vô hại.

### 10.2. Owner reference và finalizer có vai trò khác

Application do ApplicationSet tạo thường có owner reference tới parent. Khi parent bị xóa, cơ chế garbage collection có thể tác động tới các Application con.

Application lại có thể mang resources finalizer để Argo CD dọn workload khi Application bị xóa. Đây là bước khác với việc ApplicationSet tính tập đầu ra. [Application pruning và resource deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Lab chọn `preserveResourcesOnDeletion: true` từ lúc tạo mới để không thêm resources finalizer theo cơ chế đó cho các Application mới. Cần đọc finalizer live để xác minh; không giả định đổi field này về sau luôn tự loại bỏ mọi finalizer đã tồn tại.

Giữ workload khi xóa Application không phải backup. Nó cũng không bảo vệ dữ liệu khỏi namespace deletion, storage policy hoặc một thao tác xóa khác.

### 10.3. Kết thúc lab có kiểm soát

Một cách giữ lại Application để quan sát là xóa parent không cascade:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset settings-fleet --cascade=orphan
~~~

Chỉ dùng với đúng parent lab đã kiểm kê. Sau đó đọc lại Application, owner reference và finalizer. Các Application còn tồn tại vẫn có thể được Argo CD quản lý; orphan parent không có nghĩa workload ngừng mọi hoạt động sync.

Khi muốn dọn hoàn toàn lab, kiểm kê các Application thực tế đã tạo, các ConfigMap và namespace dùng một lần. Với hai Application gốc của ví dụ, có thể xóa Application và giữ workload bằng lựa chọn không cascade:

~~~bash
argocd app delete settings-dev --cascade=false --argocd-context lab

argocd app delete settings-test --cascade=false --argocd-context lab
~~~

Xác nhận đúng mục tiêu trong prompt. Nếu đã thêm stage hoặc đổi tên trong bài tập, xử lý các Application đó theo cùng kiểm kê, không chỉ chạy hai lệnh cố định rồi kết luận đã sạch.

Sau khi chắc chắn đây là tài nguyên lab của mình, xóa ConfigMap hoặc namespace lab theo quy trình môi trường. Không xóa namespace dùng chung chỉ để dọn ví dụ. Project chỉ được xóa khi không còn Application tham chiếu.

## 11. Rủi ro khi nhân rộng cấu hình

### 11.1. Một template sai có phạm vi tác động lớn

Sửa sai repo, revision, destination hoặc auto-sync ở template có thể ảnh hưởng cả tập Application. Tác động tăng theo số thành viên, không giảm chỉ vì YAML ngắn hơn.

Biện pháp vận hành nên gồm preview, kiểm tra các ranh giới, danh sách thay đổi trước/sau và triển khai thử trên phạm vi nhỏ. Một thay đổi template chung cần reviewer hiểu toàn bộ tập ứng dụng chịu ảnh hưởng.

### 11.2. Một ApplicationSet không bảo đảm thứ tự triển khai toàn cục

Sinh hai Application không tự tạo quan hệ “dev phải thành công rồi test mới chạy”. Mỗi Application có quá trình so sánh và sync riêng.

Khi cần triển khai tuần tự hoặc theo nhóm sức khỏe, xem cơ chế chuyên biệt như Progressive Syncs cùng trạng thái tính năng và điều kiện cấu hình của phiên bản. Không suy ra quan hệ phụ thuộc chỉ từ thứ tự phần tử List. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

### 11.3. Hai Application có thể cùng nhắm một tài nguyên

Tên Application khác nhau không đủ tránh trùng workload. Định danh tài nguyên còn gồm cluster, group/kind, namespace và tên.

Nếu hai phần tử cùng tạo ConfigMap `demo-settings` trong cùng namespace, có thể xảy ra tranh chấp quản lý. Kiểm tra tính duy nhất của cả Application lẫn tài nguyên đích theo thiết kế, nhất là khi triển khai chart có tên tài nguyên cố định.

### 11.4. Dữ liệu generator là đầu vào có quyền

Nếu template cho phép dữ liệu chọn project, cluster hoặc source tùy ý, người sửa dữ liệu được trao ảnh hưởng tương ứng.

Tài liệu bảo mật cảnh báo nguồn của ApplicationSet cần được kiểm soát, đặc biệt khi project được template. Giữ project cố định trong ví dụ nhập môn là một cách làm rõ ranh giới trước khi học các thiết kế linh hoạt hơn. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

AppProject không tự bảo vệ credential generator hoặc mọi hành vi của nguồn ngoài. Cần review quyền repository, dữ liệu SCM, secret và các cấu hình controller theo generator sử dụng.

## 12. Chẩn đoán theo từng tầng

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| Không thấy ApplicationSet được xử lý | CRD/controller, namespace theo dõi, quyền và conditions |
| Có parent nhưng không có Application | Generator có phần tử không, template lỗi, key thiếu, tên trùng |
| Preview lỗi | Kết nối/quyền CLI, phiên bản, cú pháp template và dữ liệu |
| Chỉ có một Application thay vì hai | Đầu ra thực tế, tên duy nhất, conditions và event |
| Application có nhưng source lỗi | Repo URL, credential, revision, path và render |
| Application bị project chặn | Project tồn tại, source/destination/tài nguyên được phép |
| Application OutOfSync nhưng chưa có workload | Child auto-sync hoặc thao tác manual sync |
| Sửa child bị ghi lại | Template/generator đang sở hữu field và update được phép |
| Bỏ phần tử nhưng Application còn | Policy delete hiệu lực, controller và trạng thái ownership |
| Xóa parent làm mất child | Owner reference và cách cascade |
| Child bị xóa nhưng workload còn | Preserve setting, finalizer và kết quả thao tác xóa |

Một số lệnh quan sát:

~~~bash
kubectl --context platform-lab -n argocd describe applicationset settings-fleet

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=settings-fleet -o yaml

argocd app get settings-dev --argocd-context lab
~~~

Khi cần log, chọn đúng pod/deployment ApplicationSet controller của cài đặt. Tên có thể khác theo Helm chart hoặc cách triển khai. Không mặc định lỗi ở application controller nếu Application còn chưa được sinh ra.

Chỉ sử dụng log và cấu hình cần thiết; không đưa token hoặc nội dung Secret vào báo cáo lỗi.

## 13. Bộ bằng chứng cho một lần thay đổi

Một bản ghi ngắn có thể gồm:

~~~text
ApplicationSet:
Source revision của manifest parent:
Generator và nguồn dữ liệu:
Số bộ tham số:
Tên Application dự kiến:
Danh sách tạo / cập nhật / loại bỏ:
Project và destination:
Policy quản lý Application hiệu lực:
Child sync policy:
Owner reference và finalizer đã kiểm tra:
Kết quả preview:
Kết quả ApplicationSet reconcile:
Kết quả từng Application:
Kết quả workload:
Phần chưa kiểm chứng:
~~~

Bộ bằng chứng cần giữ hai loại thay đổi riêng:

- Thay đổi tập hoặc spec Application do ApplicationSet.
- Thay đổi manifest workload được từng Application đọc từ source.

Một revision của parent không nhất thiết là cùng revision mà mọi workload đang sử dụng. Khi audit hoặc rollback, phải biết cần khôi phục tầng nào.

Revert template hay dữ liệu generator tạo một trạng thái mong muốn mới; nó không tự phục hồi dữ liệu đã mất hoặc bảo đảm mọi workload có thể quay ngược an toàn.

## 14. Câu hỏi tự kiểm tra

1. ApplicationSet giải quyết phần lặp nào mà Application riêng chưa giải quyết?
2. List generator có tự tạo namespace hoặc đăng ký cluster không?
3. Vì sao Application được sinh thành công nhưng workload vẫn có thể chưa tồn tại?
4. Khác biệt giữa `ApplicationSet.spec.syncPolicy` và `template.spec.syncPolicy` là gì?
5. Nếu sửa nhãn ở template metadata, ConfigMap workload có tự nhận nhãn đó không?
6. Vì sao đổi quy tắc tên Application có thể dẫn đến tạo mới và xóa cũ?
7. Tên Application khác nhau có bảo đảm không trùng tài nguyên đích không?
8. Khi thêm môi trường mới, ngoài một phần tử List cần kiểm tra những điều kiện nào?
9. `preserveResourcesOnDeletion` có thay thế backup và mọi chính sách xóa không?
10. Vì sao không nên duy trì thay đổi lâu dài bằng cách sửa trực tiếp Application con?
11. Thứ tự phần tử trong List có tạo thứ tự rollout không?
12. Người có quyền sửa dữ liệu generator có thể ảnh hưởng ranh giới quyền theo cách nào?

Bài thực hành đạt mục tiêu khi người học tạo được hai Application từ một khai báo, chỉ ra nguồn của mỗi field quan trọng và giải thích riêng kết quả sinh Application, kết quả sync workload cùng tác động vòng đời.

## Tài liệu đối chiếu

Khi thực hiện trên môi trường thật, chọn tài liệu đúng release Argo CD và kiểm tra các policy controller đang bật. Các liên kết `stable` có thể cập nhật theo phiên bản ổn định.

- [Introduction](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/) và [controller integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)
- [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/) và [danh mục generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/)
- [Go template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/) và [ApplicationSet specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [Controlling resource modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/) và [application deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/) và [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/)
