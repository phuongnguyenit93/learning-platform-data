# Lựa chọn multi-source, ApplicationSet hoặc App of Apps theo quan hệ ứng dụng

## Mục tiêu bài học

Sau bài này, bạn có thể chọn mô hình theo quan hệ thực tế: nhiều đầu vào tạo một ứng dụng, nhiều Application được sinh từ mẫu/dữ liệu, hoặc một Application cha quản lý khai báo các Application con. Bạn cũng sẽ đánh giá quyền, vòng đời, phạm vi đồng bộ và tác động khi xóa thành phần.

Bài thuộc chương **Nhiều nguồn** của module `DEVOPS_ARGO_CD`. Ba mô hình có thể kết hợp, nhưng chúng giải quyết những lớp khác nhau. Điểm bắt đầu là xác định đối tượng cần quản lý, không phải chọn cách viết YAML ngắn nhất.

## 1. Hỏi về quan hệ trước khi chọn công cụ

Một yêu cầu có thể nghe giống nhau: “Quản lý catalog cho nhiều môi trường cùng các thành phần đi kèm”. Cần làm rõ bằng dữ kiện thiết kế:

- Có một ứng dụng cần chart và values từ hai nguồn không?
- Có nhiều bản cài tương tự nhau, mỗi bản cần Application riêng không?
- Có một tập Application cần được khai báo và bootstrap từ một điểm không?
- Các thành phần có cùng chủ sở hữu, quyền, destination và chu kỳ phát hành không?
- Khi một phần thay đổi hoặc bị xóa, phần nào khác được phép thay đổi theo?

Ví dụ chart catalog và values production là hai đầu vào của một bản cài. Catalog production và catalog staging thường cần Application riêng. Catalog, hệ thống quan sát và ingress có thể là ba ứng dụng có vòng đời khác nhau dù cùng một cluster.

## 2. So sánh ba mô hình ở đúng lớp

| Mô hình | Thứ được kết hợp/sinh ra | Đơn vị vận hành chính | Trường hợp điển hình |
| --- | --- | --- | --- |
| Multi-source Application | Nhiều nguồn tạo desired của một Application | Một Application với tập tài nguyên tổng hợp | Chart bên ngoài và values trong Git |
| ApplicationSet | Mẫu và dữ liệu sinh nhiều Application | Từng Application được sinh | Cùng dịch vụ trên nhiều môi trường/cluster |
| App of Apps | Application cha quản lý manifest Application con | Cha quản lý khai báo; con quản lý workload | Tập Application bootstrap được khai báo tập trung |

Một Application nhiều nguồn không tự tạo các Application con. ApplicationSet không trực tiếp thay application-controller để triển khai Pod. App of Apps không tự biến mọi ứng dụng con thành một lần rollout nguyên tử.

Tách các lớp này giúp xác định đúng nơi sửa cấu hình, nơi đọc lỗi và quyền cần cấp.

## 3. Multi-source: một ứng dụng cần nhiều đầu vào liên quan

```mermaid
flowchart LR
    C[Chart catalog] --> A[Application catalog-prod]
    V[Values production trong Git] --> A
    A --> W[Tập tài nguyên catalog ở destination]
```

Ví dụ cấu trúc nguồn:

```yaml
sources:
  - repoURL: https://charts.example.com/platform
    chart: catalog
    targetRevision: 1.4.2
    helm:
      valueFiles:
        - $values/environments/prod/catalog.yaml
  - repoURL: https://git.example.com/platform/catalog-values.git
    targetRevision: main
    ref: values
```

Các URL/chart/version là minh họa, phải thay bằng nguồn thật. Ở đây, nguồn Git chỉ cung cấp values nếu không có path sinh resource. Application vẫn có project, destination và syncPolicy của nó.

Multi-source phù hợp khi những đầu vào cùng xác định desired của một đơn vị triển khai. Tài liệu Argo CD cảnh báo không dùng nó như cách gom tùy ý các ứng dụng không liên quan. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Nếu mỗi thành phần cần quyền, lịch phát hành hoặc destination độc lập, việc nhét thêm nguồn vào cùng Application có thể làm phạm vi thay đổi và điều tra khó rõ ràng.

## 4. Giới hạn cần chấp nhận khi dùng multi-source

Mỗi source có revision riêng; một lần triển khai là một tổ hợp đầu vào. Nâng chart nhưng không đổi values khác với đổi values khi chart giữ nguyên.

Các source sinh manifest riêng rồi được kết hợp. Không mặc định chúng tạo một filesystem chung hoặc patch chéo repository. Nếu sinh trùng group/kind/name/namespace, nguồn sau được ưu tiên và có RepeatedResourceWarning; đó không phải cơ chế merge từng field.

Một Application có policy/lịch sử/quan sát chung cho tập tài nguyên. Nếu một nguồn không đọc hoặc render được, cần xử lý lỗi đó trước khi tin rằng desired tổng hợp mới đã đầy đủ.

Quy tắc quyết định thực tế: giữ multi-source cho những đầu vào gắn với cùng một ý định triển khai; ghi nhận các revision đã được kiểm tra cùng nhau và review manifest cuối.

## 5. ApplicationSet: một quy tắc tạo nhiều Application

```mermaid
flowchart TD
    G[Dữ liệu môi trường hoặc cluster] --> S[ApplicationSet template]
    S --> A1[Application catalog-lab]
    S --> A2[Application catalog-staging]
    A1 --> W1[Tài nguyên lab]
    A2 --> W2[Tài nguyên staging]
```

ApplicationSet controller tạo/cập nhật các đối tượng Application từ generator và template. Application-controller tiếp tục quản lý workload của từng Application. [Generating Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/application-set/).

Mô hình này phù hợp khi các Application có cấu trúc lặp: cùng dịch vụ ở nhiều cluster, một tập thư mục ứng dụng, hoặc môi trường phát sinh từ dữ liệu được kiểm soát. Generator quyết định có những bản nào; template quyết định mỗi bản được khai báo ra sao.

Sửa Application con trực tiếp có thể bị ApplicationSet đưa trở về template/dữ liệu. Muốn thay đổi bền vững, cần xác định nơi sở hữu giá trị.

## 6. ApplicationSet minh họa hai môi trường thử nghiệm

Giả định repository thật có overlay lab và staging, namespace đích được chuẩn bị và project cho phép cả hai:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: catalog-environments
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: lab
            namespace: catalog-lab
          - env: staging
            namespace: catalog-staging
  template:
    metadata:
      name: 'catalog-{{.env}}'
    spec:
      project: platform-lab
      source:
        repoURL: https://git.example.com/platform/gitops-demo.git
        targetRevision: main
        path: 'apps/catalog/overlays/{{.env}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Ví dụ này sinh hai Application trên cluster cục bộ tương ứng với cài đặt, không tự đăng ký cluster mới. Với nhiều cluster, cần dữ liệu/generator và credential cluster được chuẩn bị phù hợp. [List Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

ApplicationSet vẫn có thể tạo các Application dù template chưa bật automated sync cho workload. Cần phân biệt policy điều khiển sửa/xóa Application với syncPolicy bên trong template.spec điều khiển workload. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Đừng áp dụng nguyên URL ví dụ hoặc dùng hai môi trường thử nghiệm này làm thiết kế production chưa review. Mục tiêu ở đây là đọc được hai lớp điều khiển.

## 7. App of Apps: Application cha quản lý khai báo Application con

```mermaid
flowchart TD
    R[Git chứa manifest các Application con] --> P[Application cha bootstrap]
    P --> A[Đối tượng Application catalog-lab]
    P --> B[Đối tượng Application observability-lab]
    A --> W1[Workload catalog]
    B --> W2[Workload observability]
```

Với App of Apps, tài nguyên do Application cha sinh/quản lý là các đối tượng Application. Sau khi được tạo, mỗi Application con có source, destination và policy để quản lý tài nguyên của mình.

Nguồn cha có thể là YAML thuần, Helm hoặc Kustomize theo thiết kế. Không bắt buộc tạo một chart chỉ để dùng pattern này.

Đây là một lựa chọn cho việc khai báo một tập Application có cấu hình riêng. Hướng dẫn bootstrap hiện tại của Argo CD khuyến nghị xem ApplicationSet/cluster generator cho nhiều tình huống phổ biến, đồng thời trình bày App of Apps như lựa chọn thay thế. [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

## 8. App of Apps minh họa bằng manifest thuần

Repository bootstrap có thể chứa:

```text
bootstrap/applications/lab/
├── catalog.yaml
└── observability.yaml
```

Application cha:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bootstrap-lab
  namespace: argocd
spec:
  project: bootstrap-lab
  source:
    repoURL: https://git.example.com/platform/cluster-bootstrap.git
    targetRevision: main
    path: bootstrap/applications/lab
    directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
```

Một file con `catalog.yaml` có thể là:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog/overlays/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

File observability cần là Application riêng trỏ tới nguồn/đích thật của thành phần đó, không sao chép nguyên catalog rồi để trùng tên/tài nguyên.

Cha triển khai đối tượng Application vào nơi Argo CD quản lý; con triển khai workload tới destination của con. Ví dụ chưa bật auto-sync hoặc gắn finalizer để tránh che ý nghĩa bằng mặc định vòng đời được copy thiếu hiểu biết. Trước khi dùng thực tế vẫn cần thiết kế policy và quyền đầy đủ.

## 9. App of Apps có ranh giới quyền quản trị

Khả năng tạo/sửa Application có thể cho phép chọn project và destination có quyền mạnh. Tài liệu bootstrap gọi App of Apps là công cụ dành cho quản trị viên, yêu cầu quyền ghi/review repository cha được kiểm soát và đặc biệt chú ý field project. [App of Apps và quyền quản trị](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative).

Vì vậy, chọn pattern này là quyết định về quyền, không chỉ về bố cục thư mục. Người có thể sửa file con trong repo cha có thể tác động khai báo Application; phải giới hạn phạm vi phù hợp với mô hình tổ chức.

ApplicationSet cũng cần kiểm soát dữ liệu generator và template. Nếu người không phù hợp được thay những giá trị quyết định project, source hoặc destination, một generator thuận tiện có thể mở rộng phạm vi ngoài dự định. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Với cả hai, hãy hỏi ai được đổi dữ liệu đầu vào, thay đổi nào cần review và kết quả sinh Application bị giới hạn bằng quyền nào.

## 10. Hai vòng đối soát cần được quan sát riêng

| Mô hình | Vòng quản lý khai báo | Vòng quản lý workload |
| --- | --- | --- |
| Multi-source | Application đã khai báo nhận nhiều nguồn | Cùng Application đối soát tập resource |
| ApplicationSet | Controller sinh/cập nhật Application | Mỗi Application đối soát resource của nó |
| App of Apps | Application cha đối soát các Application con | Mỗi Application con đối soát workload |

Cha Synced có thể chỉ chứng minh các Application con đã được khai báo đúng. Nó không tự chứng minh mọi workload con Healthy hoặc đạt kiểm tra chức năng. Tương tự, ApplicationSet sinh đủ số Application chưa chứng minh chúng đều render/sync thành công.

Khi điều tra, lần theo chuỗi: dữ liệu sinh/kê khai → Application cụ thể → source/render → operation → live workload. Dừng ở lớp đầu tiên sẽ bỏ sót lỗi thực tế ở lớp sau.

## 11. Thứ tự danh sách không thay cho orchestration

Multi-source không có nghĩa sync xong nguồn thứ nhất rồi mới tới nguồn thứ hai. Generator list của ApplicationSet cũng không tự tạo một thứ tự rollout theo dòng YAML.

App of Apps có thể kết hợp cơ chế sync/health phù hợp, nhưng không mặc định rằng thứ tự file hay một nhãn trên Application con bảo đảm dependency nghiệp vụ đã sẵn sàng. Cần kiểm tra health assessment và cơ chế điều phối của phiên bản/cài đặt thực tế.

Nếu ứng dụng phụ thuộc CRD/controller, database migration hoặc dịch vụ nền, thiết kế điều kiện sẵn sàng, thứ tự và cách thất bại rõ ràng. Không coi bất kỳ pattern nào là một giao dịch nguyên tử cho mọi workload/dữ liệu.

Một nhu cầu triển khai tuần tự mạnh có thể cần tính năng điều phối được hỗ trợ riêng, cùng kiểm chứng; việc đổi multi-source sang App of Apps không tự giải quyết toàn bộ dependency.

## 12. Đánh giá xóa ở cả cấp khai báo và workload

| Thay đổi | Điều cần kiểm tra |
| --- | --- |
| Bỏ một source khỏi multi-source | Resource nào mất khỏi desired và policy prune |
| Bỏ phần tử generator | Application nào không còn được sinh; policy controller |
| Xóa ApplicationSet | OwnerReferences, Application con và finalizer workload |
| Bỏ file Application con khỏi repo cha | Parent prune có xóa đối tượng con không? |
| Xóa Application con | Finalizer và policy đối với resource của con |

Với ApplicationSet, ownerReferences và resource finalizer tham gia các lớp vòng đời khác nhau. Tùy chọn giữ workload khi xóa không đồng nghĩa giữ nguyên các đối tượng Application; cần đọc đúng chính sách và trạng thái hiện có. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Với App of Apps, parent có thể xóa đối tượng Application con theo prune, rồi finalizer của con có thể tiếp tục tác động workload. Không copy finalizer/auto-prune từ ví dụ mà bỏ qua hiệu ứng dây chuyền.

Khi chuyển mô hình, kiểm tra ownership và retention trước. Không xóa controller/cha cũ rồi hy vọng mô hình mới sẽ tự nhận tài nguyên an toàn.

## 13. Ba mô hình có thể kết hợp khi mỗi lớp rõ trách nhiệm

Ví dụ hợp lý:

```text
ApplicationSet theo dữ liệu cluster
    → tạo Application catalog cho mỗi cluster
        → mỗi Application dùng multi-source chart + values
```

Hoặc một nguồn bootstrap quản lý khai báo ApplicationSet; ApplicationSet tiếp tục sinh các Application theo dữ liệu. Mỗi lớp cần có nguồn sở hữu, quyền và vòng đời được ghi nhận.

Điều cần tránh là hai cơ chế cùng quản lý một đối tượng Application, chẳng hạn vừa để ApplicationSet sinh catalog-lab vừa để parent App of Apps khai báo lại cùng đối tượng đó. Chúng có thể ghi đè ý định của nhau.

Tương tự, các Application riêng vẫn không nên tranh cùng một workload resource. Tách số Application chưa đủ; cần kiểm tra định danh tài nguyên cấp namespace và cấp cluster mà từng Application sinh.

Chỉ thêm lớp khi nó giải quyết một quan hệ cụ thể. Nhiều tầng cha/template hơn đồng nghĩa cần lần theo nhiều nguồn hơn khi điều tra hoặc khôi phục.

## 14. Chọn mô hình qua các tình huống cụ thể

| Tình huống | Lựa chọn cần ưu tiên xem xét | Lý do |
| --- | --- | --- |
| Một bản catalog dùng chart ngoài và values Git | Multi-source | Nhiều đầu vào cho cùng desired của một Application |
| Cùng catalog trên nhiều cluster cùng mẫu | ApplicationSet | Sinh Application từ dữ liệu/generator |
| Nhiều môi trường cùng cấu trúc nhưng revision khác | ApplicationSet với dữ liệu kiểm soát | Giữ đơn vị sync riêng cho từng môi trường |
| Tập Application bootstrap có khai báo riêng | ApplicationSet hoặc App of Apps theo thiết kế | Cần quản lý khai báo ở cấp Application |
| Ba dịch vụ độc lập khác team/quyền | Các Application riêng | Ranh giới vận hành/quyền cần độc lập |
| Một chart cần chỉnh vài field môi trường | Values/overlay/patch phù hợp | Có thể chưa cần thêm nhiều nguồn hoặc lớp cha |

Đây là gợi ý dựa trên quan hệ, không phải luật rằng mỗi tình huống chỉ có một cấu hình hợp lệ. Cần chứng minh nơi sở hữu cấu hình, phạm vi tác động, kiểm soát quyền và cách quan sát.

Khi số nguồn trong một Application tăng dài hoặc mọi thay đổi phải qua cùng policy dù thành phần độc lập, hãy xem lại ranh giới ứng dụng trước khi thêm workaround.

## 15. Thực hành quyết định và kiểm tra kết quả khai báo

Không cần triển khai cả ba mô hình để hoàn thành bài. Với một hệ thống lab, viết mapping dự kiến:

```text
Đầu vào nào?       Chart, values, manifest, dữ liệu cluster/môi trường
Tạo bao nhiêu App? Tên và destination của từng Application
Ai sở hữu spec?    File Application, template ApplicationSet hay repo cha
Ai được sửa?       Quyền nguồn, project và dữ liệu generator
Đổi/xóa gì?        Phạm vi Application và workload liên quan
Quan sát ở đâu?    Controller/parent, Application con và live resource
```

Nếu có môi trường được phép quan sát, dùng các lệnh đọc và thay context/namespace theo cài đặt thật:

```bash
kubectl --context management-cluster -n argocd get applicationsets
kubectl --context management-cluster -n argocd get applications
argocd app get catalog-lab --refresh
```

Với ApplicationSet, xem Application thực sự sinh ra có đúng tên, source, destination và policy không. Với App of Apps, đọc manifest của cha để xác nhận nó đang sinh các Application, rồi đọc trạng thái con riêng. Với multi-source, đọc toàn bộ source revisions và manifest tổng hợp.

Kết quả mong đợi là giải thích được chuỗi quản lý; không cần sửa live hoặc xóa một thành phần để thử hiệu ứng cascade.

## 16. Tự kiểm tra

Một đội muốn triển khai catalog trên 20 cluster, mỗi cluster có values riêng. Họ định đưa 20 nguồn vào một Application, sau đó thêm ba dịch vụ nền độc lập vào cùng danh sách để bootstrap. Họ cũng muốn xóa một phần tử là xóa đúng workload liên quan và chờ tất cả thành phần sẵn sàng theo thứ tự YAML.

Hãy đề xuất lại:

1. Đâu là đơn vị Application phù hợp và mỗi bản cần những đầu vào nào?
2. Generator/template giúp phần lặp ra sao?
3. Những dịch vụ nền có cần Application/quyền/vòng đời riêng không?
4. Có cần lớp bootstrap nào, ai được quản lý lớp đó?
5. Phải thiết kế những gì ngoài pattern để xử lý thứ tự và vòng đời xóa?

Hoàn thành bài khi bạn chọn mô hình bằng **quan hệ đầu vào, số Application và quyền/vòng đời cần quản lý**, đồng thời chỉ rõ nơi quan sát từng vòng đối soát. Cấu trúc GitOps khi đó phản ánh hệ thống thực tế và có thể vận hành khi thay đổi hoặc xảy ra sự cố.