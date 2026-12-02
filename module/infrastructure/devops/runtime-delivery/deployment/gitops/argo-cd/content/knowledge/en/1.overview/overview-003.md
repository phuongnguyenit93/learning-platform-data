# Phân chia trách nhiệm giữa CI, kho cấu hình và Argo CD

Trong quy trình phân phối ứng dụng Kubernetes theo GitOps, CI tạo ra thứ có thể triển khai, kho cấu hình ghi nhận thứ được phép chạy trong từng môi trường, còn Argo CD đối soát và đưa cluster về trạng thái đã khai báo. Ranh giới này giúp một nhóm trả lời rõ ba câu hỏi: bản dựng đã đạt yêu cầu chưa, môi trường cần chạy phiên bản nào và cluster có đang thực hiện đúng quyết định đó không.

Bài học thuộc phần **Tổng quan** của module Argo CD. Trọng tâm là thiết kế luồng bàn giao giữa các thành phần trước khi đi sâu vào Application, ApplicationSet, Helm/Kustomize, quyền truy cập và xử lý sự cố.

Sau bài học, bạn có thể:

- Giao đúng việc cho CI, kho cấu hình và Argo CD trong một lần phát hành.
- Phân biệt mã nguồn, artifact, trạng thái mong muốn và trạng thái thực tế.
- Thiết kế luồng cập nhật image, phê duyệt, promotion và rollback có thể truy vết.
- Nhận ra các tình huống hai công cụ cùng sửa một tài nguyên hoặc pipeline báo thành công nhưng ứng dụng chưa hoạt động.

## 1. Ba trách nhiệm nối tiếp nhau

Hãy xem một dịch vụ quản lý đơn hàng tên `orders`. Nhóm phát triển sửa mã, CI kiểm thử và xuất bản container image. Việc image tồn tại trong registry chỉ chứng minh có một artifact để dùng; đó chưa phải quyết định đưa artifact vào production.

Quyết định triển khai được thể hiện bằng thay đổi cấu hình, chẳng hạn cập nhật image của môi trường dev trong Git. Sau khi thay đổi đi vào revision mà Application theo dõi, Argo CD lấy cấu hình, sinh manifest, so sánh với Kubernetes và thực hiện đồng bộ nếu chính sách cho phép.

~~~mermaid
flowchart LR
    Dev["Lập trình viên"] --> Src["Git mã nguồn"]
    Src --> CI["CI: kiểm thử và build"]
    CI --> Reg["Container registry"]
    CI --> PR["Đề xuất cập nhật cấu hình"]
    PR --> Review["Kiểm tra và phê duyệt"]
    Review --> Config["Git cấu hình môi trường"]
    Argo["Argo CD"] -->|"đọc revision và render"| Config
    Argo -->|"đọc trạng thái và áp dụng manifest"| Kube["Kubernetes API"]
    Kube --> Work["Controller và workload"]
    Work -->|"kéo image khi chạy Pod"| Reg
~~~

Mũi tên từ Argo CD tới Git biểu thị việc **đọc nguồn cấu hình**. Trong luồng này, Argo CD không build image và không tự quyết định chọn một image mới chỉ vì registry vừa xuất hiện tag mới. Cần một thay đổi đầu vào triển khai hoặc một cơ chế cập nhật image được thiết kế riêng.

Trong hướng dẫn tích hợp CI chính thức, Argo CD mô tả luồng build/push image, cập nhật manifest trong Git, rồi đồng bộ Application; bước gọi sync từ CI là tùy chọn khi đã bật tự động đồng bộ. [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/)

### Bảng ranh giới công việc

| Thành phần | Chịu trách nhiệm chính | Đầu ra bàn giao | Dấu hiệu hoàn tất |
|---|---|---|---|
| CI của mã nguồn | Kiểm tra mã, chạy test, build, xuất bản artifact và bằng chứng kiểm tra | Image có định danh rõ ràng, liên kết tới commit và kết quả kiểm tra | Artifact đã xuất bản, các cổng chất lượng đã đạt |
| Kho cấu hình cùng quy trình review | Khai báo phiên bản và tham số được chấp nhận cho từng môi trường | Commit cấu hình đã được phê duyệt theo quy định | Thay đổi đã vào revision mà môi trường theo dõi |
| Argo CD | Đọc nguồn cấu hình, render, so sánh, sync và báo trạng thái | Tài nguyên được áp dụng cùng trạng thái sync/health | Revision dự kiến được đối soát; kết quả được quan sát |
| Kubernetes | Tiếp nhận tài nguyên, lập lịch, tạo Pod và vận hành các controller | Workload đang chạy hoặc sự kiện giải thích lỗi | Tài nguyên đạt điều kiện sẵn sàng phù hợp |
| Nhóm sở hữu dịch vụ | Chấp nhận kết quả vận hành và chất lượng phục vụ | Kết quả kiểm tra nghiệp vụ, chỉ số và quyết định phát hành | Dịch vụ đáp ứng tiêu chí thực tế |

Kho Git không tự phê duyệt thay đổi. Cụm từ “kho cấu hình chịu trách nhiệm” ở đây bao gồm cả quy tắc branch, kiểm tra tự động và con người được giao quyền duyệt.

## 2. CI tạo artifact; cấu hình chọn artifact

### 2.1. CI nên biết những gì?

CI cần biết cách chuyển mã nguồn thành một artifact có thể phân phối:

1. Checkout đúng commit mã nguồn.
2. Cài dependency theo cơ chế khóa phiên bản của dự án.
3. Chạy các kiểm tra được nhóm quy định.
4. Build container image.
5. Push image vào registry và lấy định danh của image đã push.
6. Công bố kết quả, chẳng hạn commit nguồn, image digest và đường dẫn tới pipeline.
7. Nếu được giao quyền, tạo pull request cập nhật kho cấu hình.

Việc tạo pull request cấu hình là một bước bàn giao hợp lý của CI. Nó không có nghĩa CI phải giữ kubeconfig production hoặc trực tiếp chạy `kubectl apply`.

Một pipeline có thể đồng thời chứa job build và job đề xuất phát hành. Điều cần tách là trách nhiệm, quyền và điều kiện kích hoạt của các job đó. Ví dụ, job build có quyền push vào registry nhưng job tạo pull request chỉ được sửa tham chiếu image trong phạm vi cấu hình đã định.

### 2.2. Kho cấu hình nên mô tả những gì?

Với mỗi ứng dụng và môi trường, Git cần chứa đủ đầu vào để xác định manifest mong muốn, ví dụ:

- Tham chiếu image được chọn.
- Cấu hình Deployment, Service và các tài nguyên liên quan.
- Helm chart cùng values, hoặc Kustomize base và overlay.
- Namespace, tham số môi trường, requests/limits và các thiết lập được nhóm quản lý.
- Định nghĩa Application hoặc ApplicationSet khi chúng cũng được quản lý bằng Git.
- Tham chiếu tới cơ chế cung cấp secret phù hợp, thay vì mật khẩu bản rõ.

Không phải mọi trạng thái của cluster đều cần ghi vào Git. Pod mới do Deployment tạo ra, trạng thái readiness hay giá trị metric là kết quả vận hành. Nếu HPA quản lý số replica, nhóm phải xác định rõ cách tránh để Git và HPA tranh quyền điều khiển cùng trường dữ liệu.

### 2.3. Ba định danh cần phân biệt

| Định danh | Trả lời câu hỏi | Ví dụ minh họa |
|---|---|---|
| Commit mã nguồn | Artifact được tạo từ mã nào? | `a1b2c3d` |
| Image digest | Nội dung image cụ thể là gì? | Một giá trị `sha256:…` lấy từ registry |
| Commit kho cấu hình | Ai đã thay đổi quyết định triển khai và thay đổi gì? | `f4e5d6a` cập nhật overlay dev |

Các giá trị rút gọn trong bảng chỉ để giải thích; khi lưu bằng chứng phát hành nên giữ định danh đầy đủ.

Image tag giúp đọc và trao đổi dễ hơn, nhưng registry có thể cho phép đổi image đứng sau một tag. Digest định danh nội dung và phù hợp khi cần tái hiện chính xác artifact. Vì vậy, luồng promotion nên giữ nguyên digest đã kiểm tra; nếu dùng tag thì cần quy tắc bảo đảm tag không bị ghi đè. [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/)

Không nên đồng nhất “commit mã nguồn mới nhất” với “phiên bản production mong muốn”. Production có thể chủ động chạy một artifact cũ hơn trong lúc bản mới đang được kiểm thử ở staging.

## 3. Tổ chức kho mã nguồn và kho cấu hình

Một cấu trúc đơn giản cho ví dụ `orders`:

~~~text
orders-source/
├── src/
├── tests/
├── Dockerfile
└── ci/

runtime-config/
├── apps/
│   └── orders/
│       ├── base/
│       │   ├── deployment.yaml
│       │   └── kustomization.yaml
│       └── overlays/
│           ├── dev/
│           │   └── kustomization.yaml
│           └── prod/
│               └── kustomization.yaml
└── argocd/
    └── applications/
        ├── orders-dev.yaml
        └── orders-prod.yaml
~~~

Trong thiết kế này:

- Thay đổi `src/` kích hoạt kiểm tra mã và build image.
- Thay đổi overlay kích hoạt kiểm tra cấu hình.
- Cập nhật số replica hoặc tài nguyên không buộc phải build lại mã.
- Quyền duyệt cấu hình production có thể khác quyền merge mã nguồn.

Tài liệu Argo CD khuyến nghị tách kho cấu hình khỏi kho mã nguồn để làm rõ lịch sử thay đổi, phân quyền và tránh vòng lặp CI do pipeline tự commit vào chính kho kích hoạt build. Đây là khuyến nghị tổ chức, không phải điều kiện bắt buộc để Argo CD hoạt động. [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/)

Một nhóm nhỏ vẫn có thể dùng cùng repository, với thư mục nguồn và cấu hình riêng. Khi đó cần path filter, quy tắc quyền và điều kiện chạy job đủ rõ. Chẳng hạn, commit bot chỉ cập nhật `deploy/` không được làm job build lại rồi tiếp tục tạo commit cấu hình vô hạn.

### Quyết định về môi trường phải có chủ đích

Trong ví dụ, cả dev và production có thể theo dõi branch `main` nhưng dùng các overlay khác nhau. Merge thay đổi overlay dev không tự có nghĩa overlay production đổi theo.

Tuy nhiên, một thay đổi trong `base/` được cả hai overlay tham chiếu có thể tác động cả hai môi trường. Quy tắc review cần xét các môi trường bị ảnh hưởng bởi phần dùng chung, thay vì chỉ dựa vào tên file vừa sửa.

Nếu mỗi môi trường theo dõi một branch hoặc một commit cố định, luồng promotion sẽ khác. Đội vận hành cần chọn mô hình theo dõi revision trước khi xây pipeline cập nhật cấu hình.

## 4. Ví dụ bàn giao bằng Kustomize và Application

Các domain, image và tên repository dưới đây là dữ liệu minh họa. Để chạy thử, thay chúng bằng tài nguyên thực. Ví dụ giả định namespace `orders-dev` đã tồn tại, Argo CD đã truy cập được repository và AppProject `orders` đã được cấu hình cho phép nguồn cùng đích triển khai tương ứng.

### 4.1. Base khai báo hình dạng workload

File `apps/orders/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/team/orders:bootstrap
          ports:
            - containerPort: 8080
~~~

File `apps/orders/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
~~~

Đây là workload tối thiểu để minh họa ranh giới công việc. Ứng dụng thực tế cần bổ sung probe, cấu hình, tài nguyên và Service theo nhu cầu. Tag `bootstrap` phải được overlay của môi trường thay thế bằng artifact đã chọn.

### 4.2. Overlay chọn phiên bản cho dev

File `apps/orders/overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: orders-dev
resources:
  - ../../base
images:
  - name: registry.example.com/team/orders
    newTag: git-a1b2c3d
~~~

Ví dụ dùng tag cho dễ đọc và giả định registry cấm ghi đè tag đó. Khi cần khóa theo nội dung, khai báo `digest` bằng giá trị thực mà registry trả về và bỏ `newTag` trong mục image này.

CI của kho cấu hình có thể chạy:

~~~sh
kustomize build apps/orders/overlays/dev
~~~

Lệnh này kiểm tra việc render và cho phép xem image cuối cùng. Nó không gửi manifest tới cluster. Việc render thành công cũng chưa chứng minh cluster có đủ quota, quyền API hoặc khả năng kéo image.

Argo CD hỗ trợ render một thư mục Kustomize có `kustomization.yaml`. Nhờ vậy, CI kiểm tra cùng loại đầu vào mà Argo CD sẽ đọc; nhóm vẫn cần kiểm soát phiên bản công cụ để hạn chế chênh lệch kết quả render. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/)

### 4.3. Application mô tả Argo CD theo dõi nguồn nào

File `argocd/applications/orders-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/platform/runtime-config.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
~~~

Ở đây có ba loại quyết định:

- `source` chọn repository, revision và đường dẫn cấu hình.
- `destination` chọn cluster và namespace đích.
- `syncPolicy` xác định cách Argo CD thực thi việc đối soát.

Với cấu hình này, một thay đổi được merge vào phần nguồn liên quan có thể được tự động đồng bộ. `selfHeal: true` cho phép Argo CD tự sửa drift ở tài nguyên đang quản lý. `prune: false` không cho auto-sync tự xóa tài nguyên chỉ vì chúng đã bị bỏ khỏi nguồn; thao tác xóa cần được xử lý theo quy trình riêng. Bật auto-sync không đồng nghĩa bật mọi hành vi tự động. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Nhóm nền tảng cần bootstrap Application vào Argo CD bằng cơ chế đã chọn. Việc đặt file Application trong Git chưa tự làm đối tượng đó xuất hiện trong cluster. Nếu Application được một ApplicationSet sinh ra, các thay đổi lâu dài nên thực hiện ở template hoặc dữ liệu nguồn của ApplicationSet.

### 4.4. Toàn bộ lần phát hành diễn ra thế nào?

1. Lập trình viên merge mã nguồn `a1b2c3d`.
2. CI kiểm tra mã, build rồi push image `git-a1b2c3d`.
3. Bot tạo pull request sửa đúng tham chiếu image của overlay dev.
4. CI cấu hình render manifest, chạy kiểm tra schema và chính sách theo quy định.
5. Người có quyền duyệt hoặc quy tắc tự động được ủy quyền chấp nhận thay đổi.
6. Pull request được merge, tạo commit cấu hình `f4e5d6a`.
7. Argo CD phát hiện nguồn đã đổi, render overlay và đối soát với cluster.
8. Kubernetes thực hiện rollout theo Deployment.
9. Nhóm dịch vụ quan sát trạng thái và kiểm tra chức năng.

CI hoàn thành bước 2 không thể đại diện cho bước 9. Mỗi giai đoạn cần có kết quả và bằng chứng riêng.

## 5. Nếu dùng Helm hoặc ApplicationSet, trách nhiệm có đổi không?

### Helm

Với Helm, kho cấu hình lưu hoặc tham chiếu chart, phiên bản chart và values dành cho môi trường. CI vẫn tạo artifact; pull request vẫn chọn phiên bản image hoặc chart cần dùng; Argo CD vẫn đối soát đầu ra.

Argo CD dùng Helm để render chart bằng `helm template` và quản lý vòng đời tài nguyên thông qua cơ chế của Argo CD. Vì vậy, nếu workload đã do Application quản lý, chạy thêm `helm upgrade` trực tiếp lên cùng tập tài nguyên sẽ tạo ra hai đường thay đổi trạng thái. [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

Một chart nâng phiên bản và một container image nâng phiên bản là hai thay đổi khác nhau. Không nên chỉ ghi “deploy bản mới” mà bỏ qua việc xác định chart nào, values nào và image nào tạo ra manifest cuối cùng.

### ApplicationSet

ApplicationSet giúp sinh nhiều Application theo template và các đầu vào, chẳng hạn danh sách môi trường hoặc thư mục Git. Nó mở rộng việc quản lý số lượng Application; nó không thay job build image của CI.

Trong mô hình có ApplicationSet, cần xác định ai được sửa generator, template và dữ liệu đầu vào. Một thay đổi nhỏ tại template có thể ảnh hưởng nhiều Application, nên phạm vi review phải tương ứng với phạm vi tác động.

Hai công cụ này không làm mất hợp đồng bàn giao: **artifact đã kiểm tra → cấu hình được chấp thuận → đối soát vào cluster**.

## 6. Cổng phê duyệt, promotion và kết quả triển khai

### 6.1. Phê duyệt nằm ở đâu?

Có thể đặt cổng trước khi merge cấu hình production, trước khi sync, hoặc kết hợp cả hai theo nhu cầu. Điểm cần làm rõ là điều kiện nào biến một đề xuất thành trạng thái được phép áp dụng.

Ví dụ:

| Môi trường | Cập nhật cấu hình | Đồng bộ | Điều kiện chuyển tiếp |
|---|---|---|---|
| Dev | Bot tạo pull request; có thể cho merge tự động sau kiểm tra | Auto-sync | Workload sẵn sàng và smoke test đạt |
| Staging | Pull request chọn artifact đã qua dev | Auto-sync hoặc theo quy trình nhóm | Kiểm tra tích hợp và tiêu chí phát hành đạt |
| Production | Reviewer có quyền chấp thuận | Auto-sync sau merge hoặc sync có kiểm soát | Theo dõi rollout, chỉ số dịch vụ và kết quả nghiệp vụ |

Đây là một thiết kế minh họa. GitOps không buộc mọi môi trường phải dùng cùng một chính sách phê duyệt.

Khi production dùng auto-sync, quyền merge vào cấu hình mà production theo dõi có ý nghĩa triển khai thực tế. Review và bảo vệ branch vì thế là một phần của ranh giới quyền vận hành.

### 6.2. Promotion là chuyển quyết định, không bắt buộc build lại

Giả sử image có digest D đã được kiểm tra ở staging. Pull request production nên tham chiếu chính digest D, kèm những khác biệt cấu hình môi trường cần thiết.

Build lại cùng một commit cho production có thể tạo artifact khác do dependency, base image hoặc môi trường build thay đổi. Nếu phải build lại, artifact mới cần được xem như một kết quả mới và có bằng chứng kiểm tra phù hợp.

Promotion bằng cách sao chép toàn bộ values của dev sang production cũng có thể vô tình đổi endpoint, replica hoặc giới hạn tài nguyên. Bot nên thay đúng trường được giao và để diff cho thấy rõ thay đổi.

### 6.3. Phân biệt ba mức thành công

- **Build thành công:** mã đã vượt kiểm tra và artifact đã được tạo.
- **Sync/health đạt kỳ vọng:** manifest được đối soát và tài nguyên có trạng thái được Argo CD đánh giá phù hợp.
- **Dịch vụ đạt tiêu chí:** các chức năng quan trọng và chỉ số phục vụ thực tế đạt yêu cầu.

`Synced` nói về sự khớp giữa trạng thái mong muốn và trạng thái được so sánh. Health là một đánh giá riêng dựa trên tài nguyên. Một Deployment có thể nhận đúng image nhưng Pod vẫn lỗi khởi động; kiểm tra nghiệp vụ còn cần quan sát vượt ngoài việc so sánh manifest. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Nếu CI cần chờ kết quả triển khai, có thể bổ sung job đọc trạng thái Argo CD hoặc nhận sự kiện. Job đó cần xác nhận đúng revision dự kiến, vì branch được theo dõi có thể đã tiến thêm trong khi job đang chờ.

## 7. Thiết kế quyền theo đường bàn giao

| Chủ thể | Quyền thường cần trong thiết kế minh họa | Giới hạn nên thể hiện rõ |
|---|---|---|
| Job build | Đọc mã nguồn, push image vào repository registry được giao | Không mặc định có quyền ghi cluster |
| Bot cập nhật cấu hình | Tạo branch/pull request trong kho cấu hình | Chỉ sửa phạm vi đã được ủy quyền; tôn trọng bảo vệ branch |
| CI kiểm tra cấu hình | Đọc cấu hình và chạy công cụ render/validate | Không cần quyền deploy để làm kiểm tra tĩnh |
| Reviewer production | Phê duyệt cấu hình theo trách nhiệm | Không chia sẻ tài khoản hoặc duyệt thay đổi ngoài phạm vi |
| Argo CD | Đọc các nguồn cần thiết, thao tác Kubernetes trong phạm vi cho phép | Giới hạn repository, cluster, namespace và loại tài nguyên |
| Người trực vận hành | Quan sát, chẩn đoán; quyền xử lý sự cố theo quy định | Mọi thay đổi khẩn cấp cần được ghi nhận và hòa giải với Git |

AppProject có thể giới hạn repository nguồn, đích triển khai và các loại tài nguyên mà Application được sử dụng. Cần phối hợp các giới hạn này với Argo CD RBAC và Kubernetes RBAC; quyền đọc Git không tự chứng minh quyền ghi vào mọi namespace. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Có ba kết nối khác nhau dễ bị nhầm:

1. **CI tới registry:** để xuất bản artifact.
2. **Argo CD tới repository:** để lấy cấu hình, chart hoặc dependency cần render.
3. **Kubernetes node tới registry:** để kéo image khi tạo Pod.

Argo CD đọc được Git không có nghĩa Pod kéo được image riêng tư. Tương tự, CI push image thành công không có nghĩa node có thông tin xác thực để pull image đó.

Không commit mật khẩu hoặc kubeconfig đặc quyền vào kho cấu hình. GitOps cần quản lý cách tham chiếu và cung cấp secret, cùng cơ chế phân quyền và xoay vòng phù hợp với hệ thống.

## 8. Các lỗi thiết kế thường gặp

### Hai bên cùng triển khai vào một tài nguyên

CI chạy `kubectl set image` sau khi build, trong khi Argo CD vẫn theo dõi một image khác trong Git. Kết quả là cluster lệch nguồn mong muốn; khi self-heal hoạt động, Argo CD có thể đưa image về giá trị trong Git.

Cách xử lý là chọn đường thay đổi có chủ đích: CI đề xuất thay đổi Git, còn Argo CD thực thi. Trong sự cố cần can thiệp trực tiếp, người trực vận hành phải kiểm soát cơ chế đối soát và đưa quyết định cuối cùng trở lại nguồn quản lý.

### Registry có bản mới nhưng Git không đổi

CI đã push `orders:v2`, nhưng overlay vẫn ghi `orders:v1`. Argo CD tiếp tục giữ v1 là hành vi đúng với cấu hình đó.

Nếu muốn tự động chọn image, cần một bot hoặc công cụ như Argo CD Image Updater với chính sách được cấu hình rõ. Công cụ đó là thành phần bổ sung; không nên ngầm giả định Argo CD lõi tự quét registry và chọn phiên bản phát hành.

### Hai pipeline hoàn thành theo thứ tự đảo ngược

Pipeline cho commit mới B hoàn thành trước pipeline cho commit cũ A. Nếu cả hai bot đều ghi “image của tôi” vào cùng overlay, A có thể ghi đè quyết định dùng B dù A là mã cũ hơn.

Có thể giảm rủi ro bằng hàng đợi cập nhật theo môi trường, kiểm tra tính mới của release trước khi merge hoặc cơ chế chống ghi đè dựa trên revision hiện tại. Git chỉ lưu lịch sử; nó không tự hiểu artifact nào là phiên bản mong muốn theo nghiệp vụ.

### Chỉ kiểm tra file được sửa

Một pull request chỉnh Kustomize base hoặc Helm values dùng chung có thể làm nhiều môi trường đổi manifest. CI cấu hình cần tính đến các overlay hoặc ứng dụng phụ thuộc phần đó, thay vì chỉ render một thư mục thuận tiện.

### Gọi sync rồi coi như hoàn tất

Sync có thể áp dụng thành công một Deployment trỏ tới image không tồn tại. Khi ấy lỗi xuất hiện ở quá trình kéo image hoặc khởi động Pod. Cần theo dõi rollout và kiểm tra phục vụ sau sync.

## 9. Chẩn đoán sự cố theo nơi chịu trách nhiệm

| Hiện tượng | Điểm cần xem trước | Hướng điều tra |
|---|---|---|
| Test hoặc build thất bại | CI mã nguồn | Log kiểm tra, dependency, cấu hình build |
| Image đã push nhưng chưa có pull request cấu hình | Bước bàn giao của pipeline/bot | Quyền Git, điều kiện tạo PR, lỗi cập nhật file |
| Pull request đã merge nhưng Application vẫn xem bản cũ | Nguồn Application | Repository, branch/commit, path, kết nối và lần refresh |
| Argo CD không sinh được manifest | Cấu hình và môi trường render | Đường dẫn, cú pháp, chart/dependency, phiên bản công cụ |
| Application OutOfSync nhưng chưa sync | Chính sách và điều kiện vận hành | Auto-sync, cửa sổ sync, quyền, lỗi thao tác trước đó |
| Apply bị từ chối | Kubernetes API và phạm vi quyền | RBAC, admission policy, CRD, quota hoặc tài nguyên không hợp lệ |
| Pod ImagePullBackOff | Kubernetes và registry | Image/digest tồn tại, quyền pull, mạng, kiến trúc image |
| Manifest khớp nhưng dịch vụ lỗi | Workload và ứng dụng | Event, log, readiness, dependency và chỉ số nghiệp vụ |
| Chỉnh tay rồi thay đổi biến mất | Chủ thể đang đối soát | Argo CD self-heal, ApplicationSet hoặc controller khác |

Bảng là điểm khởi đầu điều tra, không khẳng định mỗi hiện tượng chỉ có một nguyên nhân. Trước khi sửa, thu thập commit cấu hình, image thực tế và trạng thái Application để tránh xử lý nhầm phiên bản.

Các lệnh quan sát dưới đây giả định CLI đã được cấu hình quyền phù hợp:

~~~sh
argocd app get orders-dev --refresh
argocd app diff orders-dev

kubectl -n argocd get application orders-dev \
  -o jsonpath='{.status.sync.revision}'

kubectl -n orders-dev get deployment orders \
  -o jsonpath='{.spec.template.spec.containers[0].image}'
~~~

Revision của Application và image của Deployment trả lời hai câu hỏi khác nhau. Với Application nhiều nguồn, còn cần xem các revision tương ứng thay vì giả định chỉ có một commit.

## 10. Rollback và thay đổi khẩn cấp

### Rollback theo luồng Git

Một cách khôi phục phù hợp với mô hình đã trình bày:

1. Xác định artifact và cấu hình trước đó thực sự hoạt động.
2. Tạo thay đổi Git đưa tham chiếu image cùng cấu hình cần thiết về trạng thái đã chọn.
3. Giữ nguyên quy trình phê duyệt khẩn cấp mà tổ chức đã quy định.
4. Cho Argo CD đối soát thay đổi mới.
5. Xác minh workload và tiêu chí dịch vụ đã phục hồi.

Revert một commit cấu hình tạo ra commit mới, giữ lại dấu vết ai đưa ra quyết định khôi phục. Trước khi revert cần xem diff, vì một commit có thể chứa cả thay đổi khác ngoài phiên bản image.

Đưa manifest về bản cũ không tự khôi phục dữ liệu đã bị thay đổi. Migration cơ sở dữ liệu, định dạng thông điệp hoặc dependency bên ngoài có thể khiến image cũ không còn chạy được; kế hoạch rollback phải xét tính tương thích đó.

### Can thiệp trực tiếp trong sự cố

Một thay đổi trực tiếp bằng kubectl có thể cần thiết trong tình huống đã được quy trình vận hành cho phép. Nhóm phải biết controller nào đang sở hữu tài nguyên, quyết định có cần tạm điều chỉnh đối soát hay không và ghi nhận thời điểm cùng mục đích can thiệp.

Nếu Git vẫn chỉ định trạng thái cũ trong lúc self-heal hoạt động, sửa tay có thể bị hoàn nguyên. Nếu Application do ApplicationSet quản lý, chỉnh riêng Application cũng có thể bị nguồn sinh ghi đè. Sau xử lý cần đưa quyết định lâu dài về đúng nguồn quản lý và khôi phục chính sách vận hành đã thống nhất.

## 11. Thực hành quan sát ranh giới trách nhiệm

Thực hành trong môi trường dev riêng, với image thật đã xuất bản và tài nguyên được phép thay đổi. Ví dụ này giả định Deployment không có HPA hoặc controller khác quản lý replica.

### Phần A: Theo dấu một lần cập nhật

1. Chuẩn bị base, overlay và Application như ví dụ, thay toàn bộ địa chỉ minh họa.
2. Dùng cơ chế bootstrap của môi trường để tạo Application.
3. Chạy CI tạo một image mới; ghi lại commit nguồn và định danh image.
4. Quan sát rằng image mới trong registry chưa đủ làm overlay thay đổi.
5. Tạo pull request cập nhật image của overlay dev; xem kết quả render trước khi merge.
6. Merge và quan sát revision cấu hình, diff và quá trình sync của Application.
7. So sánh image khai báo trong Git, image trong Deployment và image thực tế của Pod.
8. Kiểm tra chức năng của dịch vụ theo cách phù hợp với ứng dụng.

Bằng chứng cần ghi lại là chuỗi **commit nguồn → artifact → commit cấu hình → revision được triển khai → kết quả vận hành**.

### Phần B: Quan sát drift có kiểm soát

Sau khi Application đã đồng bộ, có thể chủ động tạo drift trong namespace thực hành:

~~~sh
kubectl -n orders-dev scale deployment orders --replicas=5
~~~

Git trong ví dụ vẫn khai báo hai replica. Với `selfHeal: true` và đối soát đang hoạt động bình thường, Argo CD sẽ đưa trường do nó quản lý trở về trạng thái mong muốn. Thời điểm quan sát phụ thuộc lịch đối soát và hoạt động của controller.

Sau đó muốn duy trì số replica mới, hãy sửa cấu hình trong Git và thực hiện lại quy trình review. Hai hành động giống nhau về giá trị cuối nhưng khác nhau về quyền sở hữu: sửa tay tạo chênh lệch tạm thời; sửa Git đổi quyết định lâu dài.

### Phần C: Đề xuất promotion và khôi phục

Tạo pull request cho overlay production bằng đúng artifact đã đạt kiểm tra ở dev hoặc staging. Không thực hiện triển khai production chỉ để hoàn thành bài tập; có thể đánh giá diff và kết quả render trên môi trường thực hành tương đương.

Tiếp theo, tạo một pull request khôi phục tham chiếu artifact trước đó. Ghi rõ lý do, phạm vi cấu hình cần đổi và điều kiện xác minh sau khi sync. Qua đó, nhóm luyện được việc đưa quyết định phát hành và khôi phục qua cùng một đường có thể truy vết.
