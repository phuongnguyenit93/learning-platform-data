# Sử dụng Cluster generator với nhãn và bộ chọn cluster

## Mục tiêu và tình huống mở đầu

Một tổ chức đã đăng ký nhiều cluster với Argo CD: cluster dev, test, production và cluster quản trị. Khi muốn phân phối một thành phần tới các cluster non-production thuộc một vùng, việc viết tay danh sách server trong từng Application dễ tạo dữ liệu trùng lặp hoặc bỏ sót cluster mới.

Cluster generator lấy thông tin từ các đăng ký cluster của Argo CD để tạo tham số cho ApplicationSet. Nhãn và selector xác định cluster nào thuộc tập đích. Khi inventory thay đổi, tập Application có thể thay đổi theo mà không cần thêm từng Application bằng tay.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: Git làm nguồn trạng thái mong muốn, Argo CD phân phối ứng dụng Kubernetes và đối soát liên tục. Mục tiêu là chọn đúng tập cluster, hiểu dữ liệu được dùng và kiểm chứng tác động trước khi mở rộng triển khai.

Sau bài học, người học có thể:

- Phân biệt nhãn đăng ký cluster trong Argo CD với nhãn Node hoặc namespace ở cluster đích.
- Dùng `matchLabels` và `matchExpressions` để tạo tập đích rõ ràng.
- Sử dụng `name`, `nameNormalized`, `server` và metadata trong template.
- Xử lý local cluster chưa có Secret đăng ký riêng.
- Preview tập Application và phát hiện chọn quá rộng hoặc chọn thiếu.
- Đánh giá tác động của việc đổi nhãn, selector hoặc đăng ký cluster.
- Kết hợp selector với AppProject và quyền Kubernetes mà không nhầm vai trò.

Các manifest và lệnh trong bài phục vụ lab. Các kết quả được ghi là kỳ vọng cần kiểm chứng, không phải báo cáo đã chạy trên một cluster cụ thể.

## 1. Cluster generator đọc dữ liệu ở đâu?

### 1.1. Nguồn là đăng ký cluster của Argo CD

Argo CD lưu thông tin đăng ký cluster dưới dạng Secret trong namespace điều khiển, với nhãn nhận diện:

~~~yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: cluster
~~~

Các Secret đó có thể chứa tên cluster, server URL, cấu hình kết nối và credential. Cluster generator dùng inventory này để tạo tham số cho template. [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

Điều này khác với việc đọc mọi cluster mà kubeconfig trên máy người dùng có thể truy cập. Một context tồn tại ở máy cá nhân không tự trở thành cluster được generator nhìn thấy.

### 1.2. Có ba loại nhãn dễ nhầm

| Vị trí nhãn | Ví dụ | Cluster generator có tự chọn trực tiếp theo nó không? |
|---|---|---|
| Secret đăng ký cluster trong namespace Argo CD | `fleet.example.com/environment=dev` | Đây là nguồn metadata selector của bài |
| Node ở cluster đích | `topology.kubernetes.io/zone=zone-a` | Không tự trở thành nhãn đăng ký cluster |
| Namespace/workload ở cluster đích | `team=team-a` | Không tự trở thành nhãn đăng ký cluster |

Muốn chọn cluster theo một đặc tính, cần có cơ chế đưa đặc tính đó vào inventory được generator sử dụng và quản lý tính đúng của nó.

Đừng dán nhãn một Node rồi chờ ApplicationSet xuất hiện. Ngược lại, dán nhãn Secret đăng ký cluster không thay nhãn Node hay hành vi scheduler.

### 1.3. Tên Secret, tên cluster và server không giống nhau

Một đăng ký có thể có:

~~~text
metadata.name của Secret: cluster-lab-eu-xxxx
data.name sau decode:     lab-eu-1
data.server sau decode:   https://api.lab-eu.example:6443
~~~

Ba giá trị phục vụ ba việc khác nhau:

- Tên Secret để thao tác tài nguyên đăng ký trong Kubernetes.
- Tên cluster để nhận diện cluster trong Argo CD.
- Server URL để kết nối tới API cluster đích.

Không dùng tên Secret làm server và không tự thay `destination.server` bằng tên cluster. Nếu chọn destination theo name thì dùng field name đúng đặc tả, không nhập một logical name vào field server.

Base64 của Secret là cơ chế biểu diễn dữ liệu, không phải bảo vệ bí mật. Không dump toàn bộ cluster Secret vào terminal log hoặc ticket chỉ để xem nhãn.

## 2. Nhãn là hợp đồng inventory

### 2.1. Thiết kế một bộ nhãn nhỏ và rõ

Ví dụ:

~~~yaml
metadata:
  labels:
    argocd.argoproj.io/secret-type: cluster
    fleet.example.com/environment: dev
    fleet.example.com/region: eu
    fleet.example.com/team: team-a
    fleet.example.com/addons-enabled: "true"
~~~

Các nhãn biểu diễn:

| Nhãn | Ý nghĩa |
|---|---|
| environment | Phân loại dev/test/prod theo quy ước tổ chức |
| region | Vùng vận hành |
| team | Nhóm được gán theo inventory |
| addons-enabled | Chủ động tham gia tập phân phối addon |

Giá trị nhãn là chuỗi. Đặt `"true"` trong YAML để tránh nhầm boolean với chuỗi.

Nhãn không tự chứng minh thuộc tính thực của cluster. Cluster bị gán nhãn dev nhưng thực tế chạy production vẫn sẽ được chọn theo metadata nếu selector khớp. Cần người sở hữu và kiểm tra inventory.

### 2.2. Dùng điều kiện tham gia dương

Một mẫu an toàn dễ giải thích là yêu cầu đồng thời:

~~~text
Cluster có nhãn addons-enabled=true.
Environment thuộc dev hoặc test.
Có region theo quy ước.
~~~

Cách này rõ hơn việc “chọn mọi cluster không phải prod”, vì cluster chưa được phân loại không nên tự động nhận workload.

Nhãn tham gia dương cũng không thay review: ai được gắn nhãn đó có thể làm tập đích tăng lên. Quyền sửa inventory phải tương xứng với tác động.

### 2.3. Đừng nhân bản cùng cluster để làm giả nhiều đích

Không tạo nhiều Secret với cùng server URL chỉ để bài lab có nhiều dòng kết quả. Argo CD quản lý kết nối cluster theo cơ chế riêng; các bản đăng ký trùng server không tạo ra nhiều cluster độc lập hay các credential tenant độc lập như mong muốn.

Nếu chỉ có một cluster lab, thực hiện bài với một đích thực và dùng bảng inventory minh họa để suy luận nhiều đích. Khi cần kiểm chứng đa cluster, chuẩn bị các cluster thật được đăng ký đúng.

## 3. Dùng matchLabels

Ví dụ chọn cluster đã bật addon cho nhóm A:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/team: team-a
          fleet.example.com/addons-enabled: "true"
~~~

Hai điều kiện được kết hợp theo AND: cả team và addons-enabled phải khớp.

Selector không đọc annotation với cùng tên key. Nếu dữ liệu nằm trong annotation nhưng điều kiện nằm ở matchLabels, nó không có cùng ý nghĩa.

Một cluster không có nhãn yêu cầu sẽ không khớp điều kiện equality đó. Đây là lý do nhãn tham gia dương giúp tránh tự động chọn cluster chưa được phân loại.

## 4. Dùng matchExpressions

### 4.1. Các toán tử thường dùng

| Toán tử | Ý nghĩa khái quát |
|---|---|
| `In` | Key có giá trị thuộc tập được chỉ định |
| `NotIn` | Key không có giá trị thuộc tập bị loại, theo ngữ nghĩa selector Kubernetes |
| `Exists` | Có key, không quan tâm giá trị cụ thể |
| `DoesNotExist` | Không có key |

`In` và `NotIn` dùng danh sách values. `Exists` và `DoesNotExist` không dùng danh sách values theo cách đó.

Ví dụ:

~~~yaml
selector:
  matchLabels:
    fleet.example.com/addons-enabled: "true"
  matchExpressions:
    - key: fleet.example.com/environment
      operator: In
      values:
        - dev
        - test
    - key: fleet.example.com/region
      operator: Exists
~~~

Tất cả yêu cầu trong selector được kết hợp AND; riêng values của một biểu thức In là các lựa chọn trong cùng điều kiện. [Nhãn và selector Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

### 4.2. Bẫy NotIn với key không tồn tại

Không dùng:

~~~yaml
matchExpressions:
  - key: fleet.example.com/environment
    operator: NotIn
    values:
      - prod
~~~

rồi mặc định nó tương đương “chỉ dev và test”. Theo ngữ nghĩa selector, trường hợp không có key cũng cần được tính tới; cluster chưa phân loại có thể không bị loại theo cách người viết nghĩ.

Nếu mục tiêu là những giá trị đã được chấp thuận, dùng In. Nếu thực sự cần NotIn nhưng yêu cầu key tồn tại, thêm Exists và kiểm chứng ca thiếu key.

Một ca thử quan trọng là cluster không có environment. Đừng chỉ thử dev và prod rồi kết luận selector đã chặt.

### 4.3. Không có OR tùy ý giữa mọi điều kiện

Một selector không phải biểu thức boolean tự do cho mọi nhóm điều kiện. Có thể dùng nhiều generator để tạo các nhóm lựa chọn khác nhau, nhưng nếu hai nhóm cùng chọn một cluster và tạo cùng tên Application thì cần xử lý overlap.

Ví dụ một nhóm chọn region=eu, nhóm khác chọn env=dev. Cluster dev ở eu có thể thuộc cả hai. Đừng mặc định controller sẽ gộp hai kết quả theo ý định nghiệp vụ.

Kiểm tra tính duy nhất của Application output sau khi kết hợp generator.

## 5. Các tham số đưa vào template

Những tham số phổ biến từ Cluster generator:

| Tham số | Cách dùng |
|---|---|
| `name` | Tên cluster trong đăng ký |
| `nameNormalized` | Dạng tên đã được chuẩn hóa phù hợp hơn cho tên tài nguyên |
| `server` | API server URL |
| `project` | Project scope của đăng ký nếu có, có thể rỗng |
| `metadata.labels` | Map nhãn trên Secret đăng ký |
| `metadata.annotations` | Metadata annotation được cung cấp theo cơ chế phiên bản |

Không mặc định mọi annotation nội bộ của Secret đều là đầu vào ổn định để template. Một số annotation do hệ thống quản lý hoặc kích hoạt hành động có thể không được cung cấp.

### 5.1. Dùng đúng nameNormalized và server

~~~yaml
template:
  metadata:
    name: 'fleet-config-{{.nameNormalized}}'
  spec:
    destination:
      server: '{{.server}}'
      namespace: fleet-demo
~~~

Nếu tên cluster có ký tự như underscore, dùng name trực tiếp có thể tạo tên Application không hợp lệ. NameNormalized giúp xử lý tên, nhưng không bảo đảm không trùng sau chuẩn hóa.

Cũng cần kiểm tra tổng độ dài sau khi thêm tiền tố. Một tham số đã chuẩn hóa không có nghĩa mọi phép ghép chuỗi sau đó vẫn hợp lệ cho mọi field.

### 5.2. Đọc nhãn có dấu chéo hoặc gạch

Với Go Template:

~~~yaml
metadata:
  annotations:
    fleet.example.com/region: '{{ index .metadata.labels "fleet.example.com/region" }}'
~~~

Dùng index để đọc key đặc biệt. Nếu nhãn bắt buộc, selector có thể yêu cầu Exists; template cũng có thể dùng hasKey/fail khi cần thông báo rõ.

`missingkey=error` không biến mọi lời gọi index thành kiểm tra bắt buộc giống lookup field trực tiếp. Cần thiết kế hợp đồng dữ liệu và kiểm thử missing/empty/type. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### 5.3. Project scope không nên được sử dụng mù

Không tự viết `project: '{{.project}}'` rồi cho rằng mọi đăng ký đều có project phù hợp. Trường này có thể rỗng hoặc mang scope mà người viết template chưa đánh giá.

Trong bài lab, project được giữ cố định. Project-scoped cluster là một thuộc tính quản lý cần được đối chiếu với project của Application, destination được phép và credential thực tế. Selector chỉ chọn dữ liệu; nó không vượt các ràng buộc đó.

## 6. Local cluster và Secret đăng ký

### 6.1. Vì sao selector có thể không chọn local cluster?

Local cluster là cluster cài Argo CD. Mặc định, nó có thể được Argo CD biết tới mà chưa có cluster Secret riêng giống các đăng ký remote.

Khi dùng selector dựa trên nhãn của cluster Secret, local cluster mặc định đó có thể không khớp vì không có Secret mang nhãn tương ứng. Đây không phải lý do để mở selector thành mọi cluster rồi bỏ qua phạm vi.

Một selector chỉ yêu cầu `argocd.argoproj.io/secret-type: cluster` thường loại local cluster mặc định chưa có Secret; nhưng nếu local cluster đã có đăng ký Secret riêng thì không được suy ra selector đó luôn có nghĩa “remote only”. [Local cluster trong Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/#deploying-to-the-local-cluster).

### 6.2. Khi muốn đưa local cluster vào inventory có nhãn

Có thể tạo hoặc quản lý đăng ký local cluster theo cơ chế Argo CD hỗ trợ, rồi gắn các nhãn cần thiết lên Secret tương ứng. Tài liệu mô tả các lựa chọn qua UI, khai báo hoặc CLI.

Không tạo một Secret thiếu cấu hình kết nối rồi coi đó là đăng ký hoàn chỉnh. Cũng không copy credential của remote cluster vào local cluster để có đủ metadata.

Thao tác đăng ký hoặc đổi tên cluster có thể ảnh hưởng các Application dùng tên cluster. Hãy kiểm kê trước và thực hiện trên lab khi đang học.

Nếu chưa cần local cluster, giữ nó ngoài tập đích theo điều kiện rõ ràng và ghi điều đó trong report.

## 7. Lab: chọn các cluster non-production đã tham gia

### 7.1. Inventory minh họa

Giả sử Argo CD có các đăng ký thật sau:

| Tên cluster | environment | region | team | addons-enabled |
|---|---|---|---|---|
| lab-eu-1 | dev | eu | team-a | true |
| lab-us-1 | test | us | team-a | true |
| prod-eu-1 | prod | eu | team-a | true |
| unclassified | Thiếu | eu | team-a | true |
| lab-disabled | dev | eu | team-a | false |

Mục tiêu: chỉ chọn lab-eu-1 và lab-us-1. Nếu môi trường chỉ có một cluster lab hợp lệ, kỳ vọng số lượng thực tế phải dựa trên inventory của môi trường, không cố tạo thêm bản đăng ký giả.

Để tránh tác động ngoài ý định, chuẩn bị nhãn lab trước khi parent ApplicationSet lab tồn tại. Không thay nhãn của Secret đang được ApplicationSet production theo dõi chỉ để “preview”: controller có thể phản ứng với thay đổi inventory ngay khi nhãn được sửa.

### 7.2. Xem đăng ký mà không dump credential

~~~bash
argocd cluster list --argocd-context lab

kubectl --context platform-lab -n argocd get secrets -l argocd.argoproj.io/secret-type=cluster --show-labels
~~~

Context Kubernetes platform-lab là cluster điều khiển nơi cài Argo CD, không nhất thiết là tất cả cluster đích.

Bảng Secret thông thường cho thấy tên và nhãn mà không cần xuất data.config. Đối chiếu tên đăng ký với server bằng công cụ quản trị được cấp quyền; không suy từ tên Secret ngẫu nhiên.

Các cluster phải được đăng ký hợp lệ trước. Việc thêm cluster là một công việc quản trị riêng, cần credential và quyền phù hợp. [Quản lý cluster](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

### 7.3. Gắn nhãn trên đúng Secret lab

Sau khi xác định chính xác Secret của một cluster lab và kiểm tra không ảnh hưởng tập khác, ví dụ:

~~~bash
kubectl --context platform-lab -n argocd label secret cluster-lab-eu-verified fleet.example.com/environment=dev fleet.example.com/region=eu fleet.example.com/team=team-a fleet.example.com/addons-enabled=true --overwrite
~~~

`cluster-lab-eu-verified` là tên minh họa; thay bằng tên thật đã xác nhận. Không chạy nguyên văn rồi tạo một Secret mới để khớp tên ví dụ.

Với hệ thống quản lý cluster Secret từ Git hoặc công cụ khác, sửa nhãn ở đúng nguồn quản lý để chúng không bị ghi lại. Không thay data.config trong bước gắn nhãn.

Nhãn nhận diện `argocd.argoproj.io/secret-type: cluster` phải được giữ theo cấu hình đăng ký hợp lệ. Xóa nó để loại cluster khỏi generator có thể ảnh hưởng cả cơ chế nhận diện cluster của Argo CD; dùng nhãn tham gia riêng.

### 7.4. Khai báo ApplicationSet

Lưu `cluster-fleet.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: cluster-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - clusters:
        selector:
          matchLabels:
            fleet.example.com/team: team-a
            fleet.example.com/addons-enabled: "true"
          matchExpressions:
            - key: fleet.example.com/environment
              operator: In
              values:
                - dev
                - test
            - key: fleet.example.com/region
              operator: Exists
        values:
          revision: main
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'fleet-config-{{.nameNormalized}}'
      labels:
        app.kubernetes.io/part-of: cluster-fleet
      annotations:
        fleet.example.com/cluster-name: '{{.name}}'
        fleet.example.com/region: '{{ index .metadata.labels "fleet.example.com/region" }}'
    spec:
      project: fleet-lab
      source:
        repoURL: https://github.com/example/fleet-lab.git
        targetRevision: '{{.values.revision}}'
        path: demo/config
      destination:
        server: '{{.server}}'
        namespace: fleet-demo
~~~

URL repository là placeholder. Thay bằng nguồn thật khi dùng live. Mẫu chưa bật child auto-sync để có thể quan sát Application trước khi triển khai workload.

Những điểm cần đọc:

- Selector nhắm metadata của Secret đăng ký.
- Revision được truyền dưới `values` và dùng bằng `.values.revision`.
- Mỗi cluster được chọn sinh một Application trong chế độ thông thường của ví dụ.
- Destination server lấy đúng URL của cluster.
- Namespace workload cố định là fleet-demo trên mỗi cluster.
- Project cố định là fleet-lab, không lấy trực tiếp từ trường project có thể rỗng của đăng ký.

### 7.5. Xem trước tập đích

~~~bash
argocd appset generate cluster-fleet.yaml --argocd-context lab -o yaml
~~~

Kỳ vọng theo inventory minh họa:

~~~text
fleet-config-lab-eu-1 → server của lab-eu-1, namespace fleet-demo
fleet-config-lab-us-1 → server của lab-us-1, namespace fleet-demo
~~~

Không có prod-eu-1, unclassified hoặc lab-disabled.

Đọc cả tên, server, project và namespace. Một preview có đúng hai Application nhưng chỉ tới sai hai cluster vẫn sai.

Lệnh generate có thể cần kết nối và quyền server; lỗi network không phải tập rỗng hợp lệ. Preview không triển khai workload và chưa chứng minh credential cluster đủ quyền. [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 7.6. Đối chiếu selector bằng Kubernetes

Có thể dùng cùng ý nghĩa selector để nhìn các Secret phù hợp:

~~~bash
kubectl --context platform-lab -n argocd get secrets -l 'argocd.argoproj.io/secret-type=cluster,fleet.example.com/team=team-a,fleet.example.com/addons-enabled=true,fleet.example.com/environment in (dev,test),fleet.example.com/region' --show-labels
~~~

Kết quả này hỗ trợ kiểm tra inventory Secret. Nó chưa thay output ApplicationSet, vì template còn có thể lỗi tên, tham số hoặc tạo định danh trùng.

Local cluster mặc định không có Secret không xuất hiện trong bảng Secret này. Hãy đối chiếu với cơ chế local cluster đã mô tả, không gọi đó là lỗi của kubectl.

### 7.7. Các ca âm trước khi áp dụng

Tạo bản sao file để preview các selector khác nhau:

| Ca thử | Kỳ vọng |
|---|---|
| Đổi In thành chỉ dev | Chỉ cluster dev phù hợp được chọn |
| Thêm điều kiện region=eu | Giảm tập theo vùng |
| Bỏ nhãn tham gia khỏi selector | Có thể mở rộng tập; phải nhìn danh sách tăng |
| Dùng NotIn prod mà không yêu cầu environment tồn tại | Có nguy cơ chọn unclassified |
| Chọn region không có | Tập rỗng cần giải thích |
| Mở thành clusters: {} | Tập có thể gồm nhiều cluster và local cluster ngoài ý định |
| Hai generator có phạm vi overlap | Cần kiểm tra Application trùng tên |
| Tên cluster khác nhau nhưng normalize trùng | Cần phát hiện collision đầu ra |

Không cần sửa nhãn live để thực hiện các ca selector này. Sửa bản đề xuất rồi generate giúp tránh thay inventory đang được parent khác theo dõi.

Nếu cần thử thay nhãn, chỉ dùng inventory lab riêng khi chắc chắn chưa có controller live nào gây tác động ngoài kế hoạch.

## 8. Từ preview đến triển khai thật

### 8.1. Điều kiện project và cluster phải sẵn sàng

Trước khi áp dụng parent:

~~~text
Project fleet-lab đã tồn tại.
Repository workload được project cho phép và đọc được.
Mọi server được chọn nằm trong destination được phép.
Namespace fleet-demo đã có trên từng cluster hoặc có cơ chế tạo được review.
Loại tài nguyên workload được cho phép.
Credential triển khai có quyền cần thiết, không vượt nhu cầu.
Không có Application trùng tên/ownership.
~~~

Cluster generator không tự tạo project, namespace, credential hay kết nối cluster.

AppProject là lớp kiểm soát độc lập với selector. Nhãn chọn cluster không cấp quyền triển khai vào mọi namespace của cluster đó. [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 8.2. Workload lab đơn giản

Repository có thể chứa `demo/config/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: fleet-demo-settings
data:
  message: "hello-fleet"
~~~

Không ghi namespace trong source để mỗi Application sử dụng namespace đích theo thiết kế lab.

Nếu có nhiều cluster, cùng tên ConfigMap trên các cluster khác nhau là các tài nguyên khác nhau. Nếu hai Application cùng nhắm một cluster/namespace/name, cần kiểm tra tranh chấp quản lý.

### 8.3. Áp dụng parent và kiểm tra từng tầng

Sau khi các điều kiện đã được xác minh trong lab:

~~~bash
kubectl --context platform-lab apply -f cluster-fleet.yaml

kubectl --context platform-lab -n argocd get applicationset cluster-fleet -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=cluster-fleet
~~~

Đối chiếu owner reference và destination của từng child. Nhãn tiện tìm kiếm nhưng không thay việc kiểm tra ownership nếu có nghi ngờ.

Vì child chưa auto-sync, workload chưa tự xuất hiện chỉ vì Application được sinh. Khi muốn thử triển khai, diff và sync đúng Application lab, sau đó kiểm tra ConfigMap trên đúng cluster đích bằng context tương ứng.

Không dùng platform-lab để đọc workload remote rồi kết luận không có tài nguyên. Context điều khiển và context cluster đích cần được ghi rõ.

## 9. Truyền values theo nhóm cluster

Cluster generator có thể truyền giá trị bổ sung:

~~~yaml
generators:
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: dev
          fleet.example.com/addons-enabled: "true"
      values:
        revision: main
  - clusters:
      selector:
        matchLabels:
          fleet.example.com/environment: test
          fleet.example.com/addons-enabled: "true"
      values:
        revision: release-lab
~~~

Template dùng:

~~~yaml
source:
  targetRevision: '{{.values.revision}}'
~~~

Các nhóm cần được thiết kế không overlap nếu cùng tạo một tên Application cho mỗi cluster. Trong ví dụ, environment chỉ có một giá trị nên hai điều kiện equality dev/test tách nhau theo hợp đồng.

Nếu values lấy từ annotation hoặc label, người được sửa metadata đó có thêm ảnh hưởng tới source revision. Review quyền sửa metadata và danh sách revision được phép, không chỉ selector.

Không bỏ tiền tố `values.` khi truy cập. `.revision` và `.values.revision` là hai đường dữ liệu khác nhau.

## 10. Nhãn động, phiên bản Kubernetes và độ tin cậy

Một số phiên bản/cấu hình hỗ trợ tự bổ sung thông tin cluster vào nhãn khi bật cơ chế tương ứng, như nhãn Kubernetes version được tài liệu Cluster generator mô tả.

Khi dùng phiên bản làm selector:

- Xác định nhãn được lấy và cập nhật bởi thành phần nào.
- Kiểm tra định dạng giá trị thực tế.
- Hiểu rằng selector In so giá trị, không tự làm phép so sánh semver.
- Thử hành vi khi cluster nâng cấp hoặc tạm mất kết nối.
- Không dùng nhãn cũ làm bằng chứng duy nhất về năng lực cluster.

Ví dụ chọn một chuỗi version cụ thể không đồng nghĩa “mọi version lớn hơn phiên bản đó”. Nếu cần quy tắc tương thích phức tạp, nên có inventory hoặc cơ chế tính tập được quản lý rõ.

Tương tự, nhãn region và environment không tự được xác minh với hạ tầng cloud. Độ tin cậy của selector phụ thuộc độ tin cậy của inventory.

## 11. Thay nhãn có thể thay vòng đời Application

### 11.1. Thêm nhãn tham gia

Một cluster mới khớp selector có thể dẫn tới Application mới. Nếu template child bật auto-sync, workload có thể được triển khai mà không cần người tạo Application thủ công.

Do đó, một thay đổi nhãn cần được review như thay đổi tập triển khai, không chỉ metadata.

### 11.2. Bỏ nhãn hoặc đổi giá trị

Cluster không còn khớp có thể không còn thuộc tập Application được sinh. Nếu policy cho phép delete, child có thể bị xóa và vòng đời workload phụ thuộc finalizer/cấu hình liên quan.

Đừng thử gỡ nhãn trên cluster có workload thật mà chưa đánh giá tác động. Chỉ “bỏ khỏi selector” không có nghĩa tự động giữ nguyên mọi thứ đang chạy.

Policy như create-update có thể ngăn controller xóa child do thay đổi tập, nhưng không đồng nghĩa dừng child hoặc chặn mọi đường xóa qua parent. [Kiểm soát sửa đổi Application](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### 11.3. Preserve không phải backup

`preserveResourcesOnDeletion: true` trong mẫu hỗ trợ lựa chọn giữ workload theo cơ chế không thêm resources finalizer cho Application mới tương ứng. Cần kiểm tra child live; không giả định đổi field về sau đã gỡ mọi finalizer cũ.

Ngay cả khi workload được giữ, namespace deletion, storage policy hoặc thao tác khác vẫn có thể xóa tài nguyên. [Vòng đời ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

### 11.4. Xóa đăng ký cluster khác với bỏ nhãn tham gia

Không xóa cluster Secret hoặc unregister cluster để tạm ngừng rollout. Việc đó có thể làm mất kết nối quản lý, ảnh hưởng nhiều Application và gây khó phục hồi.

Dùng cơ chế thay đổi tập hoặc policy phù hợp với mục tiêu, cùng kế hoạch vòng đời rõ ràng. Không dùng một thay đổi inventory rộng để giải quyết nhu cầu tạm dừng một ứng dụng.

## 12. Ranh giới quyền và ownership của inventory

Những người hoặc công cụ có thể sửa cluster Secret metadata có thể ảnh hưởng tập ApplicationSet. Cần kiểm kê:

~~~text
Ai được đăng ký hoặc xóa cluster?
Ai sửa label/annotation?
Ai quản lý source khai báo Secret?
Ai có quyền sửa ApplicationSet selector/template?
Ai quản lý project và credential của cluster?
Ai có thể gắn nhãn tham gia cho production hoặc cluster quản trị?
~~~

Nhãn team không phải cơ chế phân quyền Kubernetes. Cluster có nhãn team-a nhưng credential vẫn quyền quản trị cluster thì cần các lớp project, admission và credential phù hợp để giới hạn tác động.

Tương tự, project-scoped registration không tự giảm quyền token bên trong credential. Scope metadata và quyền thực thi là hai việc khác nhau.

Nguồn dữ liệu ApplicationSet có mức ảnh hưởng lớn, đặc biệt nếu template cho phép dữ liệu chọn project hoặc destination rộng. [Bảo mật ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 13. Chẩn đoán theo từng tầng

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không chọn cluster nào | Nhãn ở đúng Secret chưa? Selector có quá chặt không? |
| Chọn cả cluster chưa phân loại | NotIn/điều kiện thiếu key, nhãn tham gia |
| Local cluster không xuất hiện | Nó có Secret riêng không? Selector có nhãn yêu cầu không? |
| Local cluster xuất hiện ngoài ý định | Selector rỗng hoặc local đã có Secret mang nhãn |
| Đúng Secret nhưng sai server output | Data đăng ký, template server/name, nguồn override |
| Application name không hợp lệ/trùng | nameNormalized, prefix, độ dài, các tên sau chuẩn hóa |
| Preview đúng nhưng sync lỗi | Project, source, kết nối, credential, namespace, admission |
| Đổi nhãn rồi bị trả về | Git/operator khác đang quản lý metadata |
| Bỏ nhãn nhưng child còn | Policy delete, reconcile hoặc ownership |
| Nhãn version không như kỳ vọng | Cơ chế auto-label, định dạng, thời điểm cập nhật |
| Có nhiều child trỏ cùng một đích | Đăng ký trùng, generator overlap, template định danh |
| ConfigMap remote không thấy | Đang đọc đúng context cluster đích chưa? |

Khi điều tra, đọc metadata cần thiết và dùng công cụ quản trị được cấp quyền; không xuất toàn bộ data.config hoặc token.

Một lỗi kết nối không có nghĩa selector sai. Ngược lại, preview có Application không chứng minh cluster đang reachable.

## 14. Bộ bằng chứng và kết thúc lab

Một lần thay selector hoặc inventory nên có:

~~~text
Parent ApplicationSet và revision:
Client/server version:
Danh sách đăng ký cluster liên quan:
Nhãn đã dùng và chủ thể sở hữu:
Selector trước/sau:
Tập cluster dự kiến:
Tập Application preview:
Application tạo mới/không còn được sinh:
Project và destination:
Policy update/delete hiệu lực:
Finalizer/vòng đời đã review:
Kết quả live sau áp dụng:
Phần chưa kiểm chứng:
~~~

Ghi cả các cluster bị loại và lý do. Chỉ chụp hai cluster được chọn có thể bỏ sót một cluster production bị chọn thêm.

Nếu chỉ preview, không có parent/child mới được tạo từ lệnh đó. Nếu đã áp dụng, kiểm kê Application và workload trước khi xóa. Có thể giữ child bằng lựa chọn orphan parent lab khi đó là mục tiêu đã quyết định, nhưng child còn tồn tại vẫn có thể tiếp tục được Argo CD quản lý.

Khôi phục nhãn lab chỉ sau khi đã đánh giá các ApplicationSet sử dụng chúng. Không xóa nhãn nhận diện cluster hoặc credential đăng ký như bước dọn metadata thông thường.

## 15. Câu hỏi tự kiểm tra

1. Selector của Cluster generator đọc nhãn ở đâu?
2. Nhãn trên Node có tự trở thành nhãn cluster trong Argo CD không?
3. Tên Secret, tên cluster và server URL khác nhau như thế nào?
4. Vì sao NotIn prod không tương đương chỉ chọn dev/test?
5. MatchLabels và matchExpressions trong cùng selector kết hợp thế nào?
6. Hai generator overlap có thể tạo vấn đề gì?
7. Local cluster mặc định chưa có Secret ảnh hưởng selector ra sao?
8. NameNormalized có bảo đảm duy nhất và mọi kiểu metadata đều hợp lệ không?
9. Thêm nhãn tham gia có thể dẫn tới tác động triển khai nào?
10. Tại sao không nên xóa đăng ký cluster để tạm dừng rollout?
11. Preview đúng tập có chứng minh credential đủ quyền không?
12. Vì sao người sửa inventory cần được đưa vào mô hình quyền GitOps?

Bài thực hành đạt mục tiêu khi người học chọn đúng tập cluster bằng điều kiện rõ ràng, giải thích các trường hợp bị loại và kiểm chứng cả đầu ra Application lẫn ranh giới triển khai phía sau.

## Tài liệu đối chiếu

Các liên kết stable có thể cập nhật theo release. Đối chiếu phiên bản Argo CD và cơ chế đăng ký cluster hiện có, đặc biệt với local cluster, metadata được cung cấp và tính năng auto-label.

- [Cluster generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/)
- [Declarative cluster setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters) và [cluster management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/)
- [Kubernetes labels and selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/) và [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/) và [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
