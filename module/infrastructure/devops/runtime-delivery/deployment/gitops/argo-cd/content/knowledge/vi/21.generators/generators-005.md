# Kết hợp nguồn tham số bằng Matrix generator

## Mục tiêu và tình huống mở đầu

Một nhóm có hai dịch vụ, catalog và orders, cần triển khai vào hai môi trường dev và test. Mỗi dịch vụ có source path riêng; mỗi môi trường có namespace riêng. Nếu ghi từng Application bằng tay, cần bốn bản cấu hình với nhiều trường giống nhau.

Matrix generator kết hợp các bộ tham số từ hai generator con. Với hai nguồn độc lập, nó tạo các tổ hợp giữa hai tập đầu vào. Template sau đó dùng tham số của cả hai chiều để sinh Application.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: Git làm nguồn trạng thái mong muốn, ApplicationSet tạo các Application và Argo CD đối soát workload với Kubernetes. Mục tiêu là biểu diễn đúng các tổ hợp được phép, tránh nhân rộng ngoài ý định và giữ rõ nguồn của từng tham số.

Sau bài học, người học có thể:

- Giải thích Matrix bằng bảng tổ hợp cụ thể.
- Phân biệt Matrix với hai generator ngang hàng và Merge generator.
- Viết một ApplicationSet dùng Matrix kết hợp hai List generator.
- Dự đoán số lượng, tên, source và destination của Application đầu ra.
- Kết hợp generator có quan hệ phụ thuộc theo đúng thứ tự.
- Xử lý key trùng và tham số path của nhiều Git generator.
- Nhận diện giới hạn cấu trúc, quyền và vòng đời.
- Preview cả tập trước khi áp dụng thay đổi.

Các kết quả lab là kỳ vọng cần kiểm chứng trên môi trường của người học. Bài không khẳng định đã thực thi các lệnh trên một cluster cụ thể.

## 1. Hiểu Matrix bằng hai tập dữ liệu

### 1.1. Hai chiều độc lập

Chiều dịch vụ:

~~~yaml
- serviceName: catalog
  sourcePath: apps/catalog
- serviceName: orders
  sourcePath: apps/orders
~~~

Chiều môi trường:

~~~yaml
- environment: dev
  targetNamespace: matrix-dev
- environment: test
  targetNamespace: matrix-test
~~~

Matrix kết hợp thành:

| serviceName | sourcePath | environment | targetNamespace |
|---|---|---|---|
| catalog | apps/catalog | dev | matrix-dev |
| catalog | apps/catalog | test | matrix-test |
| orders | apps/orders | dev | matrix-dev |
| orders | apps/orders | test | matrix-test |

Mỗi dòng kết quả có thể trở thành một Application. Template không cần tự chạy hai vòng lặp để tạo cả tập; Matrix tạo các bộ tham số rồi ApplicationSet áp dụng template cho từng bộ.

### 1.2. Công thức số lượng có điều kiện

Khi hai generator độc lập tạo N và M bộ tham số hợp lệ:

~~~text
Số tổ hợp tham số dự kiến = N × M
~~~

Hai dịch vụ nhân hai môi trường cho bốn tổ hợp. Thêm một dịch vụ làm tăng thêm hai tổ hợp trong ví dụ đó.

Công thức này chưa chứng minh có bốn Application hợp lệ. Nếu tên trùng, tham số không hợp lệ, template lỗi hoặc generator có điều kiện phụ thuộc, kết quả thực tế cần được kiểm tra riêng.

Đừng gọi Matrix là cơ chế “gộp hai danh sách rồi giữ nguyên số phần tử”. Nó kết hợp các bộ tham số theo tổ hợp, không chỉ nối hai mảng.

### 1.3. Mỗi tổ hợp phải có ý nghĩa nghiệp vụ

Nếu orders chỉ được chạy ở dev còn catalog chạy cả hai môi trường, tích đầy đủ 2 × 2 tạo thêm một tổ hợp không mong muốn.

Khi đó cần thiết kế nguồn dữ liệu hoặc điều kiện chọn sao cho chỉ các cặp được phép được sinh. Không tạo tất cả rồi dựa vào việc sync lỗi để ngăn các tổ hợp không hợp lệ.

Một câu hỏi thiết kế quan trọng:

> Mỗi thành viên ở chiều A có thật sự được phép kết hợp với mọi thành viên ở chiều B không?

Nếu câu trả lời là không, cần quan hệ phụ thuộc, danh sách cặp được quản lý rõ hoặc cấu trúc khác phù hợp.

## 2. Phân biệt Matrix với các cách kết hợp khác

| Cách khai báo | Ý nghĩa chính | Ví dụ nhu cầu |
|---|---|---|
| Hai generator ngang hàng | Mỗi generator tạo tập tham số theo khai báo của nó | Hai nhóm ứng dụng hoặc cluster được gom vào một parent |
| Matrix | Kết hợp đầu ra hai generator con thành tổ hợp | Mỗi dịch vụ trên mỗi môi trường |
| Merge | Ghép/ghi đè theo merge key và thứ tự của cơ chế Merge | Cấu hình nền cùng ngoại lệ cho một số cluster |
| Một List chứa sẵn các cặp | Tập kết hợp được liệt kê trực tiếp | Chỉ một số app/environment được phép |
| Template workload Helm/Kustomize | Render tài nguyên trong một Application | Cấu hình Deployment/Service của từng đơn vị |

Hai mục `list` ngang hàng trong `spec.generators` không tự tạo tích Descartes. Muốn Matrix, phải có một generator `matrix` với các generator con của nó.

Merge không phải tên gọi khác của Matrix. Cần hiểu merge key và quy tắc của Merge trước khi chọn nó để biểu diễn override. [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/), [Merge generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

## 3. Đọc cấu trúc Matrix

~~~yaml
spec:
  generators:
    - matrix:
        generators:
          - list:
              elements:
                - serviceName: catalog
                  sourcePath: apps/catalog
                - serviceName: orders
                  sourcePath: apps/orders
          - list:
              elements:
                - environment: dev
                  targetNamespace: matrix-dev
                - environment: test
                  targetNamespace: matrix-test
~~~

Có hai cấp khác nhau:

- `spec.generators` chứa Matrix.
- `matrix.generators` chứa hai generator con.

Mỗi phần tử generator con chỉ nên khai báo một loại generator. Không đặt `list` và `git` trong cùng một phần tử rồi kỳ vọng controller tự chọn.

Theo tài liệu hiện tại, Matrix trực tiếp kết hợp hai generator con. Những cấu trúc lồng còn có giới hạn riêng; Kubernetes nhận YAML không có nghĩa controller sẽ sinh tham số thành công.

## 4. Thiết kế hợp đồng tham số

### 4.1. Mỗi key nên có một chủ sở hữu rõ ràng

Với bài toán ví dụ:

| Key | Nguồn sở hữu | Ý nghĩa |
|---|---|---|
| serviceName | Generator dịch vụ | Thành phần tên Application |
| sourcePath | Generator dịch vụ | Đường dẫn workload |
| environment | Generator môi trường | Thành phần tên và phân loại môi trường |
| targetNamespace | Generator môi trường | Namespace workload |
| Project | Template cố định | Ranh giới ứng dụng |
| Repository | Template cố định | Nguồn workload đã duyệt |
| Server | Template cố định trong lab | Cluster đích |

Đặt tên key theo ý nghĩa giúp tránh hai nguồn cùng phát `name` hoặc `revision` với nghĩa khác nhau.

Nếu dịch vụ và cluster đều có một key name, template có thể không còn rõ đang dùng tên nào. Ưu tiên `serviceName` và `clusterName` trong dữ liệu tự thiết kế, đồng thời hiểu các key tự động của generator.

### 4.2. Tên Application phải phân biệt cả hai chiều

~~~yaml
metadata:
  name: '{{ printf "%s-%s" .serviceName .environment | normalize }}'
~~~

Nếu tên chỉ là `{{.serviceName}}`, hai môi trường của catalog tạo cùng tên. Matrix đã tạo bốn tổ hợp nhưng template không tạo bốn định danh duy nhất.

Chuẩn hóa tên giúp đáp ứng quy tắc ký tự, nhưng có thể làm hai chuỗi khác nhau thành cùng tên. Kiểm tra toàn bộ tập sau render, không chỉ từng chuỗi.

### 4.3. Định danh workload cũng cần không xung đột

Tên Application khác nhau chưa bảo đảm workload khác nhau. Hai Application có thể trỏ tới cùng cluster, namespace và manifest có cùng tên tài nguyên.

Trong lab:

- Catalog và orders có tên ConfigMap khác nhau.
- Dev và test có namespace khác nhau.

Như vậy, bốn Application không cùng quản lý một ConfigMap duy nhất. Đây là một điều kiện thiết kế, không phải Matrix tự tạo sự cô lập.

### 4.4. Missing key khác giá trị sai

Bài dùng:

~~~yaml
goTemplate: true
goTemplateOptions:
  - missingkey=error
~~~

Thiếu key được template lookup có thể gây lỗi sớm. Key tồn tại nhưng rỗng, sai kiểu hoặc chứa destination ngoài phạm vi vẫn cần validation.

Không fallback project hoặc server về một đích quản trị chỉ để template không báo lỗi. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

## 5. Lab: hai dịch vụ nhân hai môi trường

### 5.1. Phạm vi và chuẩn bị

Phần đầu có thể thực hiện bằng preview mà chưa tạo parent live.

Chuẩn bị:

- Argo CD/CLI hỗ trợ Matrix và Go Template.
- Argo CD context `lab` đúng server.
- Nếu áp dụng live: Kubernetes context `platform-lab`, namespace điều khiển `argocd` theo cài đặt.
- Repository thật thay URL placeholder.
- AppProject `matrix-lab` cho phép repository, cluster lab và hai namespace.
- Namespace `matrix-dev`, `matrix-test` được tạo trước khi sync workload.
- Không có Application lab trùng tên từ một parent khác.

Không cần cấp quyền quản trị cluster cho người học chỉ để preview. Nếu môi trường yêu cầu quyền API cho generate, dùng cơ chế lab đã chuẩn bị và phân biệt lỗi quyền với lỗi template.

### 5.2. Chuẩn bị source workload

Cấu trúc repository:

~~~text
apps/
├── catalog/
│   └── configmap.yaml
└── orders/
    └── configmap.yaml
~~~

Catalog:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  service: catalog
  purpose: matrix-lab
~~~

Orders:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
data:
  service: orders
  purpose: matrix-lab
~~~

Hai manifest không ghi namespace. Mỗi Application sử dụng namespace đích theo thiết kế.

Repository và revision phải thực sự tồn tại nếu chuyển từ preview sang triển khai. Matrix không tạo source path hoặc branch giúp người vận hành.

### 5.3. ApplicationSet đầy đủ

Lưu `matrix-lab.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: matrix-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - matrix:
        generators:
          - list:
              elements:
                - serviceName: catalog
                  sourcePath: apps/catalog
                - serviceName: orders
                  sourcePath: apps/orders
          - list:
              elements:
                - environment: dev
                  targetNamespace: matrix-dev
                - environment: test
                  targetNamespace: matrix-test
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: '{{ printf "%s-%s" .serviceName .environment | normalize }}'
      labels:
        app.kubernetes.io/part-of: matrix-lab
      annotations:
        lab.example.com/service: '{{.serviceName}}'
        lab.example.com/environment: '{{.environment}}'
    spec:
      project: matrix-lab
      source:
        repoURL: https://github.com/example/matrix-lab.git
        targetRevision: main
        path: '{{.sourcePath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.targetNamespace}}'
~~~

Chưa có child auto-sync. Project, repository và server được giữ cố định để tách bài toán kết hợp tham số khỏi bài toán mở rộng quyền.

`preserveResourcesOnDeletion` là lựa chọn vòng đời cho lab từ lúc tạo mới, không phải cơ chế dừng mọi xóa hoặc thay backup.

### 5.4. Preview

~~~bash
argocd appset generate matrix-lab.yaml --argocd-context lab -o yaml
~~~

Kỳ vọng:

| Application | Source path | Destination namespace |
|---|---|---|
| catalog-dev | apps/catalog | matrix-dev |
| catalog-test | apps/catalog | matrix-test |
| orders-dev | apps/orders | matrix-dev |
| orders-test | apps/orders | matrix-test |

Kiểm tra đủ cả bốn cặp, không chỉ số lượng. Mỗi Application phải giữ đúng project, repo, revision và server.

Generate sử dụng khả năng CLI/server tương ứng và có thể cần kết nối/quyền. Nó không phải bằng chứng mọi workload đã render hoặc sync thành công. [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 5.5. Thay đổi từng chiều

Thêm một dịch vụ `billing` với path riêng. Kỳ vọng độc lập 3 × 2 = 6 tổ hợp.

Khôi phục hai dịch vụ rồi thêm môi trường stage. Kỳ vọng 2 × 3 = 6 tổ hợp, nhưng danh sách Application khác trường hợp trên.

Hai lần cùng count sáu vẫn có tác động khác. Cần xem tên, source và destination, không dùng count làm bằng chứng duy nhất.

### 5.6. Các ca âm

| Ca thử trên bản sao | Điều cần phát hiện |
|---|---|
| Bỏ environment khỏi tên | Hai môi trường tạo cùng Application name |
| Thiếu sourcePath | Missing key khi template đọc |
| TargetNamespace rỗng | Cần validation; missingkey không đủ |
| Thêm namespace quản trị | Giá trị có thể render nhưng phải bị policy/ràng buộc chặn |
| Bỏ hết phần tử một chiều | Tập kết quả cần được giải thích, không tự coi là an toàn |
| Thêm ba generator con trực tiếp | Không phù hợp giới hạn Matrix được tài liệu mô tả |
| Hai loại generator trong cùng phần tử | Controller có thể báo lỗi dù YAML được nhận |
| Thêm key trùng nghĩa khác nhau | Cần kiểm tra mode, kiểu và quy tắc gộp |
| Cùng tên tài nguyên ở cùng destination | Nguy cơ hai Application tranh quản lý |

Không áp dụng các bản lỗi live để biết chúng có lỗi hay không. Preview và validation giúp phát hiện nhiều trường hợp trước đó.

### 5.7. Quan sát live nếu cần

Sau khi project, namespace, source và quyền đã sẵn sàng trên lab:

~~~bash
kubectl --context platform-lab apply -f matrix-lab.yaml

kubectl --context platform-lab -n argocd get applicationset matrix-lab -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=matrix-lab
~~~

Đọc owner reference và spec child để đối chiếu với preview. Nhãn giúp tìm nhanh, không thay kiểm tra ownership.

Vì child chưa auto-sync, có thể quan sát bốn Application mà chưa triển khai ConfigMap. Khi thực hiện sync, chọn đúng ứng dụng lab, xem diff và kiểm tra ConfigMap trong đúng namespace.

Một Application triển khai thành công không chứng minh ba Application còn lại thành công. Theo dõi từng child và tập chung.

## 6. Matrix với Git và Cluster generator

Một nhu cầu thực tế là triển khai mỗi thành phần trong Git tới mỗi cluster được chọn.

Đoạn generator minh họa:

~~~yaml
generators:
  - matrix:
      generators:
        - git:
            repoURL: https://github.com/example/platform-components.git
            revision: main
            directories:
              - path: components/*
        - clusters:
            selector:
              matchLabels:
                fleet.example.com/addons-enabled: "true"
              matchExpressions:
                - key: fleet.example.com/environment
                  operator: In
                  values:
                    - dev
                    - test
~~~

Template có thể sử dụng:

~~~yaml
metadata:
  name: '{{ printf "%s-%s" .path.basename .nameNormalized | normalize }}'
spec:
  project: platform-nonprod
  source:
    repoURL: https://github.com/example/platform-components.git
    targetRevision: main
    path: '{{.path.path}}'
  destination:
    server: '{{.server}}'
    namespace: platform-components
~~~

Các đoạn này là cấu trúc minh họa, cần ghép vào ApplicationSet đầy đủ và điều chỉnh quyền/project cho môi trường.

Ở đây:

- Git cung cấp `path` và các trường con.
- Cluster generator cung cấp tên, server và metadata đăng ký.
- Matrix kết hợp hai chiều.
- Template chọn cả component lẫn cluster.

Cluster generator dùng đăng ký cluster của Argo CD, không tự đọc mọi context trên máy hoặc nhãn Node remote. Đích cluster và credential phải được chuẩn bị trước. [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

Nếu Git có 5 component và selector chọn 8 cluster độc lập, dự kiến có 40 tổ hợp. Một thay đổi glob thành 50 component làm mức tác động tăng mạnh.

## 7. Khi generator thứ hai phụ thuộc generator thứ nhất

### 7.1. Từ tích độc lập sang lựa chọn theo từng đầu vào

Giả sử mỗi file cấu hình môi trường chứa `environment` và `workloadPath`. Ta chỉ muốn kết hợp nó với cluster cùng nhãn môi trường.

~~~yaml
generators:
  - matrix:
      generators:
        - git:
            repoURL: https://github.com/example/fleet-inventory.git
            revision: main
            files:
              - path: environments/*/config.json
        - clusters:
            selector:
              matchLabels:
                fleet.example.com/environment: '{{.environment}}'
                fleet.example.com/enabled: "true"
~~~

File dev có thể chứa:

~~~json
{
  "environment": "dev",
  "workloadPath": "apps/dev"
}
~~~

File test có cấu trúc tương tự. Generator thứ hai sử dụng environment do generator thứ nhất cung cấp để tính selector.

### 7.2. Thứ tự có ý nghĩa

Nguồn tạo tham số phải đứng trước nguồn sử dụng nó. Không đảo cluster lên trước rồi vẫn dùng `.environment` chưa được tạo.

Cũng không thiết kế hai generator cần tham số của nhau theo vòng tròn. Matrix không phải bộ giải phụ thuộc tùy ý.

Với dạng phụ thuộc này, số lượng không nhất thiết là N × M của hai tập cố định:

~~~text
Tổng số tổ hợp = tổng số kết quả phù hợp của chiều thứ hai
                cho từng bộ tham số chiều thứ nhất.
~~~

Ví dụ dev chọn ba cluster, test chọn một cluster thì tổng là bốn, không phải hai nhân tổng bốn thành tám.

### 7.3. Cần xét cặp trùng

Nếu hai file đầu vào cùng khai báo environment dev và dẫn tới cùng tên Application, mỗi file có thể chọn lại cùng cluster.

Tên template phải có đủ thành phần định danh phù hợp với hợp đồng dữ liệu, và nguồn phải ngăn record trùng. Không dựa vào việc môi trường có tên khác nhau trong thư mục nếu template chỉ đọc field environment từ nội dung.

## 8. Key trùng, override và sự khác nhau giữa các mode

### 8.1. Không dùng một quy tắc đơn giản cho mọi trường hợp

Hai generator có thể cùng sinh key `revision`, `name`, `path` hoặc một object lồng.

Không nên dạy rằng “nguồn sau luôn thắng” hoặc “mọi key trùng khác giá trị luôn báo lỗi”. Cách gộp phụ thuộc chế độ template, kiểu dữ liệu, cơ chế triển khai và phiên bản.

Mã nguồn Matrix được tham chiếu tách nhánh Go Template và nhánh kết hợp map chuỗi. Trong nhánh Go Template, việc merge tham số có thứ tự riêng; nhánh còn lại dùng hàm kết hợp chuỗi với kiểm tra xung đột. Khi điều tra, chọn tag đúng bản triển khai. [Mã nguồn Matrix generator](https://github.com/argoproj/argo-cd/blob/master/applicationset/generators/matrix.go).

### 8.2. Override có chủ đích cần ca kiểm tra riêng

Tài liệu có ví dụ dùng một nguồn cho giá trị riêng từng stage, nguồn khác cho default chung.

Một tình huống đơn giản:

~~~text
Nguồn thứ nhất, giá trị riêng:
  environment: dev
  revision: hotfix-lab

Nguồn thứ hai, giá trị nền:
  revision: main
  owner: platform
~~~

Với chế độ Go Template và hành vi merge được tài liệu/mã nguồn tương ứng mô tả, giá trị riêng ở nguồn thứ nhất có thể được dùng thay revision nền. Không tự suy ra rằng đổi thứ tự generator vẫn giữ nguyên kết quả.

Cần thử cả:

- Key chỉ có ở nguồn nền.
- Key có ở cả hai nguồn với chuỗi không rỗng khác nhau.
- Chuỗi rỗng, null, boolean false hoặc số 0 nếu hợp đồng có dùng.
- Object/list lồng nếu có.

Không mở rộng một kết quả override chuỗi thành bảo đảm cho mọi kiểu và mọi giá trị empty. Nếu chưa cần override, dùng key riêng cho từng nguồn.

### 8.3. Thứ tự phục vụ cả dependency và precedence

Một thiết kế có thể vừa phụ thuộc dữ liệu của nguồn trước vừa có key trùng cần override. Đổi thứ tự để sửa precedence có thể làm hỏng dependency.

Đây là dấu hiệu cần đơn giản hóa hợp đồng dữ liệu hoặc tách tên key. Không giải quyết bằng cách thử đảo thứ tự đến khi preview “đẹp” mà không giải thích quy tắc.

## 9. Hai Git generator và pathParamPrefix

### 9.1. Vấn đề không chỉ nằm ở key do người dùng đặt

Git generator tự bổ sung tham số liên quan path. Khi Matrix kết hợp hai Git generator, cả hai có thể có các key path cùng tên nhưng mô tả các đường dẫn khác nhau.

Nếu không phân tách, dữ liệu có thể xung đột hoặc một nguồn che dữ liệu nguồn kia theo mode/phiên bản. Dù không có lỗi rõ ràng, template vẫn có thể đọc nhầm đường dẫn.

### 9.2. Dùng prefix cho tham số path tự động

Ví dụ:

~~~yaml
generators:
  - matrix:
      generators:
        - git:
            repoURL: https://github.com/example/fleet-inventory.git
            revision: main
            files:
              - path: apps/*.json
            pathParamPrefix: app
        - git:
            repoURL: https://github.com/example/fleet-inventory.git
            revision: main
            files:
              - path: 'targets/{{.appName}}/*.json'
            pathParamPrefix: target
~~~

Nguồn thứ nhất cung cấp appName. Nguồn thứ hai đọc các target dành cho app đó.

`pathParamPrefix` giúp tách nhóm tham số path tự động của hai generator. Nó không tự đổi tên mọi key trong nội dung JSON/YAML. Nếu cả hai file đều khai báo `environment` với nghĩa khác nhau, hợp đồng dữ liệu vẫn cần được xử lý.

Khi đọc path trong Go Template, đối chiếu cấu trúc object sau prefix theo phiên bản; không chép cú pháp phẳng từ ví dụ engine cũ một cách máy móc. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 9.3. Tên output và số lượng vẫn cần kiểm tra

Hai app, mỗi app có hai target có thể tạo bốn tổ hợp theo quan hệ dữ liệu. Nhưng nếu tên Application chỉ lấy clusterName, hai app cùng target vẫn trùng.

Dùng đủ app và target trong tên, rồi kiểm tra server/namespace và định danh workload. Prefix path giải quyết một nhóm key; nó không giải quyết mọi vấn đề định danh.

## 10. Các giới hạn cấu trúc cần biết

Theo tài liệu Matrix hiện tại:

- Matrix trực tiếp nhận hai generator con.
- Một phần tử generator không nên đồng thời chứa nhiều loại generator.
- Template override đặt trên generator con của Matrix không được hỗ trợ như template generator thông thường theo giới hạn được mô tả.
- Generator kết hợp như Matrix/Merge có giới hạn độ sâu lồng.
- Nguồn tiêu thụ tham số phải đứng sau nguồn sinh tham số.
- Không có phụ thuộc vòng giữa hai nguồn.

Không đưa ba generator ngang hàng trực tiếp vào `matrix.generators` rồi kỳ vọng nó tự tạo ba chiều.

Nếu cần nhiều chiều, có thể phải dùng cấu trúc lồng được hỗ trợ, chuẩn bị inventory tổ hợp trước hoặc tách ApplicationSet. Chọn thiết kế mà người vận hành có thể giải thích số lượng và quyền; không chỉ chọn cách làm CRD nhận file.

Một lỗi chỉ xuất hiện ở controller dù Kubernetes đã nhận YAML là điều có thể xảy ra. Validation API và tính hợp lệ của quá trình sinh là hai lớp khác nhau.

## 11. Kiểm tra trước khi áp dụng thay đổi Matrix

### 11.1. Báo cáo hai chiều và tập kết quả

Ghi lại:

~~~text
Nguồn A:
  Loại generator, revision và số bộ tham số.

Nguồn B:
  Loại generator, revision/selector.
  Độc lập hay phụ thuộc nguồn A?

Hợp đồng key:
  Key riêng.
  Key trùng có chủ đích.
  Quy tắc override đã kiểm chứng.

Kết quả:
  Số tổ hợp dự kiến và thực tế.
  Định danh Application duy nhất.
  Source, project và destination.
  Thành viên tạo mới/không còn được sinh.
~~~

Đối với dữ liệu động, ghi thời điểm và inventory liên quan. Một cluster được gắn nhãn sau preview có thể làm tập kết quả thay đổi trước hoặc sau áp dụng.

### 11.2. So baseline, candidate và live

Ba trạng thái cần đối chiếu:

- Đầu ra của khai báo cũ.
- Đầu ra của đề xuất mới.
- Application live thực sự thuộc parent.

Không chỉ so file parent. Một dòng mở rộng glob hoặc selector có thể nhân cả chiều còn lại.

Live có thể khác đầu ra do ignore, policy create-only/create-update hoặc ngoại lệ khác. Cần ghi các điều kiện đó trước khi gọi một Application là sẽ được update/delete.

### 11.3. Ngưỡng số lượng không thay danh sách đích

Một gate có thể báo số lượng không vượt ngưỡng nhưng vẫn chuyển một component từ dev sang production.

Kiểm tra cả:

~~~text
Có project ngoài allowlist không?
Có cluster/namespace quản trị không?
Có Application name trùng không?
Có source revision hoặc repo ngoài ý định không?
Có resource đích bị nhiều Application cùng quản lý không?
Có thay đổi auto-sync/prune không?
~~~

Matrix tạo tổ hợp tham số; nó không đánh giá đầy đủ ý nghĩa bảo mật của những tổ hợp đó.

## 12. Quyền và phạm vi tác động

### 12.1. Mỗi nguồn có thể làm tăng tập triển khai

Nếu nguồn A là danh sách app và nguồn B là cluster inventory:

- Thêm một app có thể đưa app đó tới mọi cluster phù hợp.
- Thêm một cluster có thể đưa mọi app tới cluster đó.
- Đổi nhãn cluster có thể chuyển môi trường hoặc tập component.
- Đổi field trong file inventory có thể chuyển source/destination theo template.

Người được sửa một chiều có ảnh hưởng tới các tổ hợp với chiều còn lại. Đây phải là một phần của mô hình review và quyền GitOps.

### 12.2. Giữ project và đích quản trị dưới kiểm soát

Không lấy project tùy ý từ dữ liệu người dùng không được giao quyền quản trị. Nếu template project hoặc destination bằng dữ liệu generator, nguồn dữ liệu đó trở thành đầu vào quyền.

Tài liệu ApplicationSet cảnh báo cần kiểm soát nguồn, đặc biệt với project được template. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

AppProject và credential Kubernetes là lớp bảo vệ phía sau, không phải lý do để bỏ review tập tổ hợp trước.

### 12.3. Matrix không tạo giao dịch rollout

Sinh nhiều Application không tự tạo thứ tự “catalog trước orders” hoặc “dev trước test”. Các Application có quá trình sync riêng theo cơ chế cấu hình.

Nếu cần triển khai tuần tự hoặc theo health, cần một chiến lược được hỗ trợ riêng. Thứ tự dòng trong bảng tổ hợp không phải thứ tự bảo đảm của rollout.

## 13. Vòng đời khi một chiều thay đổi

Bỏ một dịch vụ khỏi nguồn A có thể làm mọi tổ hợp của dịch vụ đó không còn được sinh. Bỏ một môi trường khỏi nguồn B có thể ảnh hưởng mọi dịch vụ trong môi trường đó.

Nếu một chiều rỗng, tập kết quả của mô hình độc lập có thể rỗng. Phải phân biệt:

- Nguồn thực sự không còn phần tử.
- Lỗi đọc nguồn.
- Lỗi template.
- Selector vô tình quá chặt.
- Policy controller ngăn một loại thay đổi.

Không coi output rỗng là một biện pháp tạm dừng vô hại. Nó có thể dẫn tới loại bỏ child nếu policy cho phép.

Tác động lên workload còn phụ thuộc owner reference, finalizer và preserve policy. Giữ workload khi xóa Application không thay backup hoặc bảo vệ dữ liệu khỏi mọi đường xóa.

Khi kết thúc lab đã áp dụng live, kiểm kê parent cùng tất cả child thực tế, kể cả các phần tử đã thêm trong bài tập. Không xóa namespace dùng chung chỉ để dọn ví dụ.

## 14. Chẩn đoán theo nguồn và bước xử lý

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| Không có output | Nguồn A/B có dữ liệu không, lỗi đọc có bị che không |
| Count thấp hơn dự kiến | Dependency/selector lọc theo từng record, tên trùng, generator lỗi |
| Count tăng mạnh | Glob/selector mở rộng, tích các chiều |
| Missing key ở generator thứ hai | Thứ tự nguồn, hợp đồng key và cú pháp Go Template |
| Key trùng cho kết quả bất ngờ | Mode template, precedence, kiểu dữ liệu và phiên bản |
| Path lấy sai từ hai Git | PathParamPrefix và cấu trúc path sau render |
| Child template không có tác dụng | Giới hạn template override trong Matrix |
| Kubernetes nhận nhưng controller lỗi | Giới hạn số generator, một loại mỗi phần tử, độ sâu lồng |
| Application có nhưng sync lỗi | Project, source workload, destination, credential hoặc admission |
| Chỉ một app triển khai đúng | Kiểm tra từng tổ hợp, source path và tài nguyên đích |
| Sửa child bị trả về | Parent/generator đang sở hữu field |
| Bỏ một phần tử làm nhiều child mất | Phạm vi tích tổ hợp và policy vòng đời |

Một lỗi kết nối dịch vụ Git/SCM không phải bằng chứng tập không còn thành viên. Pipeline phải xử lý lỗi thay vì chuyển mọi output lỗi thành mảng rỗng.

Khi debug, không in token hoặc toàn bộ Secret đăng ký cluster. Chỉ thu thập tham số cần giải thích kết quả đã được làm sạch.

## 15. Câu hỏi tự kiểm tra

1. Hai List ngang hàng trong spec.generators có tự tạo 2 × 2 tổ hợp không?
2. Khi nào công thức N × M áp dụng trực tiếp?
3. Generator thứ hai phụ thuộc nguồn thứ nhất làm cách đếm thay đổi thế nào?
4. Vì sao tên Application phải phân biệt cả hai chiều?
5. Hai Application khác tên có thể cùng quản lý một ConfigMap không?
6. Vì sao nên dùng serviceName thay vì dùng name cho mọi nguồn?
7. Key trùng có luôn lỗi hoặc nguồn sau luôn thắng không?
8. PathParamPrefix có đổi tên mọi key trong nội dung file không?
9. Tại sao nguồn tiêu thụ tham số phải đứng sau nguồn tạo tham số?
10. Matrix trực tiếp có nhận ba generator con không?
11. Thêm một cluster vào inventory có thể ảnh hưởng bao nhiêu ứng dụng?
12. Vì sao output rỗng không nên được coi là cách dừng rollout?
13. Preview thành công có bảo đảm mọi tổ hợp được project cho phép không?
14. Bằng chứng nào cần có trước khi merge thay đổi một chiều dữ liệu?

Bài thực hành đạt mục tiêu khi người học dự đoán và kiểm chứng được từng tổ hợp, chỉ ra nguồn của các field và giải thích rõ giới hạn về key, số lượng, quyền cùng vòng đời.

## Tài liệu đối chiếu

Đối chiếu đúng release Argo CD, mode template và kiểu dữ liệu đang dùng. Tài liệu stable hoặc nhánh master có thể cập nhật; các ví dụ override cần được kiểm chứng trên bản triển khai cụ thể.

- [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/) và [Merge generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/)
- [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/)
- [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/) và [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/)
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [Mã nguồn Matrix generator](https://github.com/argoproj/argo-cd/blob/master/applicationset/generators/matrix.go)
