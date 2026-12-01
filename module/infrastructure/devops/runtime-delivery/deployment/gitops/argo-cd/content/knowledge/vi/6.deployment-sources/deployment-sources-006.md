# Sinh tài nguyên từ thư mục YAML và điều khiển phạm vi đệ quy

Directory source là cách Argo CD đọc các manifest Kubernetes đã được khai báo trực tiếp trong Git. Bạn chọn repository, revision và thư mục; Argo CD chọn các file phù hợp, đọc tài nguyên rồi dùng tập tài nguyên đó để đối chiếu với cluster.

Điểm cần kiểm soát không chỉ là YAML đúng cú pháp, mà còn là **đúng tập file thuộc một ứng dụng**. Bật đệ quy ở thư mục quá rộng có thể đưa cả tài nguyên thử nghiệm hoặc môi trường khác vào Application. Bài này hướng dẫn `recurse`, `include`, `exclude` và một lab kiểm chứng tập tài nguyên trước khi sync.

## 1. Directory source xử lý đầu vào thế nào?

Với manifest thuần, mỗi file đã mô tả tài nguyên Kubernetes, ví dụ ConfigMap, Deployment hoặc Service. Directory source không tự điền biến Helm, không tự chạy overlay Kustomize và không tự thay chuỗi `${ENVIRONMENT}` bằng cấu hình máy bạn.

Luồng cần hình dung:

```text
Repository + revision
        -> source.path
        -> duyệt file theo recurse
        -> lọc file theo đuôi và include/exclude
        -> đọc manifest
        -> tập tài nguyên mong muốn
        -> diff/sync với cluster đích
```

Một file có thể chứa nhiều tài liệu YAML ngăn bằng `---`, nên số file không nhất thiết bằng số tài nguyên. Tài nguyên được nhận diện theo loại API, kind, namespace và tên, không theo tên file. Đổi tên file mà giữ nguyên định danh object không đồng nghĩa tạo một resource tên mới.

Argo CD có thể tự phát hiện Helm khi thư mục có `Chart.yaml`, Kustomize khi có file kustomization, hoặc dùng directory nếu không có cấu hình/công cụ khác được chọn. Khi khai báo `source.directory` tường minh, bạn đang chọn cách xử lý directory, không phải yêu cầu phát hiện riêng từng thư mục con rồi tự build mỗi chart/overlay. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/)

Nếu nguồn thực tế là chart hoặc overlay, chọn bộ render đúng. Đừng cố sửa một lỗi Helm template bằng cách bật `directory.recurse` để tìm nhiều YAML hơn.

## 2. Chọn `path` hẹp trước khi nghĩ tới đệ quy

Ví dụ cấu trúc repository lab:

```text
gitops-demo/
├── applications/
│   └── directory-lab.yaml
└── apps/
    └── directory-demo/
        ├── configmap.yaml
        ├── service.yaml
        ├── workloads/
        │   └── deployment.yaml
        ├── examples/
        │   └── demo-configmap.yaml
        └── docs/
            └── README.md
```

Application sẽ chọn `path: apps/directory-demo`. File Application nằm ngoài thư mục nguồn để nó không vô tình trở thành resource con khi quét directory.

Không chọn `path: .` ở gốc repository chỉ vì cần tìm mọi manifest. Nếu gốc chứa `apps/dev`, `apps/prod`, manifests nền tảng và Application của nhiều nhóm, một lần bật recurse có thể thay đổi lớn phạm vi quản lý.

Đường dẫn source tính từ gốc Git repository tại revision đã chọn, không phải đường dẫn trên laptop. Chỉ nội dung đã commit và push tới ref mà Argo CD đọc mới có tác dụng. Khi file có trên máy nhưng chưa có trên remote, đổi cờ recursion không giúp Argo CD thấy file đó.

## 3. Chuẩn bị các manifest của lab

Lab dùng bốn file tài nguyên: ba file dự định triển khai cùng nhau và một ConfigMap ví dụ cần loại ra. Namespace workload `gitops-demo` đã được cấp sẵn. Các manifest dưới đây không khai báo namespace để Application bổ sung namespace đích cho tài nguyên namespaced.

### 3.1. `apps/directory-demo/configmap.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo-page
data:
  index.html: |
    <html><body><h1>Directory source lab</h1></body></html>
```

### 3.2. `apps/directory-demo/service.yaml`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: directory-demo
spec:
  selector:
    app: directory-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

### 3.3. `apps/directory-demo/workloads/deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: directory-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: directory-demo
  template:
    metadata:
      labels:
        app: directory-demo
    spec:
      containers:
        - name: web
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: page
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: page
          configMap:
            name: directory-demo-page
```

Image tag ở đây chỉ minh họa một workload cho lab. Trước khi sync thật, thay bằng image/tag hoặc digest được môi trường của bạn chấp nhận. Việc đọc manifest trong bài không tự kiểm chứng khả năng kéo image hay chạy container.

### 3.4. `apps/directory-demo/examples/demo-configmap.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: directory-demo-example
data:
  purpose: "Example only; exclude this resource from the application"
```

File này là manifest hợp lệ, vì vậy không có lý do gì để Argo CD biết nó chỉ là ví dụ nếu bạn không giới hạn phạm vi. Nội dung trong `data.purpose` không phải một chỉ dẫn tự động bỏ qua.

`docs/README.md` chỉ chứa ghi chú cho con người. Không cần đưa file cấu hình CI hoặc Helm values vào thư mục deploy chỉ để minh họa: file đuôi YAML không tự trở thành manifest Kubernetes đúng.

## 4. Mặc định chỉ đọc cấp đầu của source path

Sau khi commit/push các file, tạo Application manual. Giả định Argo CD cài tại `argocd`, repository đọc được, project `default` cho phép nguồn/đích và cluster tại chỗ quản lý namespace lab.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: directory-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/directory-demo
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

Thay URL `your-org` bằng repository của bạn. `recurse: false` được ghi tường minh để thấy ý định; đây cũng là hành vi mặc định khi không bật recurse. Với thư mục của lab, chỉ hai file cấp đầu `configmap.yaml` và `service.yaml` được chọn. Deployment trong `workloads/` chưa nằm trong tập nguồn.

Directory source nhận các định dạng manifest được hỗ trợ, trong đó `.yaml`, `.yml`, `.json` là các dạng dùng cho manifest thuần. Bài này chỉ dùng YAML. Mặc định chỉ xét file ngay dưới `source.path`; bật recurse mới mở duyệt xuống các thư mục con. [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

Nếu sync ngay ở bước này, nguồn chỉ có ConfigMap và Service, chưa có Deployment của lab. Vì vậy **chưa sync**: trước hết kiểm tra phạm vi bằng manifest render.

Trên context cluster cài Argo CD, lưu file Application thành `applications/directory-lab.yaml`, kiểm tra và apply:

```bash
kubectl config current-context
kubectl apply --dry-run=server -f applications/directory-lab.yaml
kubectl apply -f applications/directory-lab.yaml
argocd app get directory-lab --app-namespace argocd --refresh
argocd app manifests directory-lab --app-namespace argocd
```

Kubernetes dry-run ở đây kiểm tra object Application, chưa chạy toàn bộ luồng render Git. `app manifests` mới giúp bạn xem đầu ra nguồn mà Argo CD tạo. Trong các bước lab, giữ cùng commit Git để thay đổi số resource phản ánh thay đổi cấu hình directory, không bị trộn với commit mới ngoài ý định. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

## 5. Bật `recurse` mở rộng phạm vi duyệt

Thay phần directory thành:

```yaml
directory:
  recurse: true
```

Lưu qua nguồn đang quản lý Application rồi đọc lại manifest. Với các file lab, kết quả mong đợi là bốn tài nguyên: ConfigMap trang, Service, Deployment và ConfigMap ví dụ. README không được chọn theo bộ lọc đuôi manifest mặc định.

Điều cần học là Deployment đã được tìm thấy **đồng thời** với tài nguyên ví dụ không muốn quản lý. Recurse chỉ diễn đạt “đi xuống thư mục con”, không hiểu thư mục nào là production, thư mục nào là examples hoặc ai chịu trách nhiệm với chúng.

Không có một số cấp đệ quy cụ thể trong boolean `recurse`. Nếu cần chỉ một nhánh hoặc một tập file, hãy thu hẹp `path` hoặc thêm các pattern rõ ràng; đừng giả định tên `workloads` tự được ưu tiên hơn `examples`.

Trong mô hình lab quản lý trực tiếp, CLI tương đương có thể là:

```bash
argocd app set directory-lab --app-namespace argocd --directory-recurse
```

Để tắt, dùng `--directory-recurse=false`. Nếu Application do Git hoặc ApplicationSet quản lý, sửa file/template nguồn thay vì để CLI và controller ghi đè nhau. [argocd app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/)

## 6. Dùng `include` và `exclude` để chọn tập file

### 6.1. Pattern tính tương đối với source path

Với `path: apps/directory-demo`, Deployment có đường dẫn tương đối là `workloads/deployment.yaml`. Khi viết filter, bắt đầu từ vị trí đó, không thêm lại prefix `apps/directory-demo/`.

Một cách tường minh cho lab:

```yaml
directory:
  recurse: true
  include: '{configmap.yaml,service.yaml,workloads/*.yaml}'
```

Đây là một chuỗi glob với nhiều lựa chọn trong `{...}`, không phải YAML list. Nó chọn hai file cấp đầu và YAML dưới nhánh workloads, không chọn ConfigMap trong examples.

Pattern không tự bật recursion. Nếu vẫn để `recurse: false`, một pattern có `workloads/*.yaml` không khiến Argo CD tự đi vào workloads. Cần cả quyền duyệt phạm vi và điều kiện chọn file phù hợp.

### 6.2. Loại nhánh không thuộc ứng dụng

Một cấu hình khác, phù hợp với cây lab hiện tại:

```yaml
directory:
  recurse: true
  include: '*.yaml'
  exclude: 'examples/*'
```

`include` rỗng không giới hạn thêm bằng include; `exclude` loại file khớp. Nếu một file khớp cả hai, nó bị loại. Các pattern của directory dùng cú pháp glob của Argo CD, không phải regex hay Git pathspec; wildcard có thể khớp qua dấu phân cách thư mục. Vì vậy không suy ra `*.yaml` chỉ chọn cấp đầu theo cách shell của bạn có thể xử lý.

Thứ tự lọc và đường dẫn tương đối được thể hiện trong mã nguồn repo-server; lấy tập manifest render làm bằng chứng cho phiên bản đang vận hành. [Directory file selection trong repo-server](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/reposerver/repository/repository.go)

Nếu cần nhiều exclude, có thể viết:

```yaml
directory:
  recurse: true
  include: '{*.yaml,*.yml}'
  exclude: '{examples/*,scratch/*}'
```

Ví dụ này không có nghĩa `scratch` đã tồn tại trong lab; nó minh họa nhiều nhánh được loại. Khi thêm thư mục mới, xem lại liệu nó sẽ tự được nhận vào tập nguồn theo pattern hiện tại hay không.

### 6.3. Luôn quote pattern trong CLI

Với Application lab được quản lý trực tiếp:

```bash
argocd app set directory-lab --app-namespace argocd --directory-recurse --directory-include '*.yaml' --directory-exclude 'examples/*'
```

Quote giữ pattern để Argo CD xử lý, tránh shell mở rộng thành các tên file trên máy chạy CLI. Các cờ directory còn có trong lệnh tạo Application; nếu dùng UI, chọn Directory và cấu hình các trường tương ứng, sau đó đọc lại YAML đã lưu. [argocd app create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_create/)

Không chạy đồng thời nhiều cách quản lý cho một Application nếu chưa xác định nguồn nào là cấu hình chính thức.

## 7. Bảng dự đoán kết quả của lab

Mỗi file tài nguyên lab chứa đúng một object, nên có thể dự đoán như sau:

| Directory config | ConfigMap trang | Service | Deployment | ConfigMap ví dụ |
| --- | --- | --- | --- | --- |
| `recurse: false`, không filter thêm | Có | Có | Không | Không |
| `recurse: true`, không filter thêm | Có | Có | Có | Có |
| `recurse: true`, include ba vị trí đã chọn | Có | Có | Có | Không |
| `recurse: true`, include YAML, exclude `examples/*` | Có | Có | Có | Không |
| `recurse: false`, include ba vị trí đã chọn | Có | Có | Không | Không |
| Cấu hình ba resource nhưng exclude thêm `workloads/*` | Có | Có | Không | Không |

Trước mỗi lần lưu thay đổi, tự dự đoán tập tài nguyên, rồi so với `argocd app manifests`. Đếm theo kind/name thay vì chỉ số dòng hoặc tên file. Với manifest nhiều document hoặc danh sách tài nguyên, cần kiểm tra từng object trong đầu ra.

Ở trạng thái cuối của bài, bạn cần có đúng ba resource dự định: `ConfigMap/directory-demo-page`, `Service/directory-demo`, `Deployment/directory-demo`. Không có `ConfigMap/directory-demo-example`.

## 8. Những cách bỏ file cần hiểu đúng

### 8.1. `.gitignore` không thay bộ lọc directory

Gitignore giúp Git bỏ qua những file chưa được theo dõi theo quy tắc của Git. Nó không tự gỡ file đã được commit khỏi lịch sử/commit và không phải lời khai báo rằng Argo CD phải bỏ một manifest đã có trong nguồn. Nếu file đã được theo dõi, thêm tên nó vào `.gitignore` chưa khiến nó biến mất khỏi ref remote. [gitignore documentation](https://git-scm.com/docs/gitignore)

Để loại file khỏi tập nguồn, dùng cấu trúc repository, source path hoặc include/exclude đã được kiểm chứng. Nếu cần gỡ file khỏi Git, đó là thay đổi nội dung nguồn phải review cùng tác động tới tài nguyên.

### 8.2. Đuôi file tùy chỉnh cần hỗ trợ tương ứng

Không đổi đuôi một manifest sang `.yaml.example` rồi cho rằng nó vẫn được đọc tự động. Bộ lọc đuôi mặc định sẽ bỏ nhiều đuôi không chuẩn trước khi pattern include có cơ hội chọn.

Tài liệu hiện hành có `directory.disableExtensionFilter` để xử lý đuôi tùy chỉnh ở phiên bản hỗ trợ. Nếu bật, phải tự giới hạn include/exclude đủ rõ; nó không phải cờ nên bật để “đọc được tất cả”. Lab dùng `.yaml` chuẩn và không cần tùy chọn này. Khi dùng một trường mới, kiểm tra CRD/server/CLI của bản đang cài thay vì chỉ nhìn tài liệu stable mới nhất.

### 8.3. Chỉ dẫn bỏ render theo file

Argo CD còn có chỉ dẫn comment ở phiên bản hỗ trợ:

```yaml
# +argocd:skip-file-rendering
apiVersion: v1
kind: ConfigMap
metadata:
  name: example-not-for-deploy
```

Đây là cơ chế bỏ xử lý **file**, không chỉ một document trong file nhiều YAML documents. Nếu dùng, kiểm tra lại đầu ra render và giữ lý do bỏ trong quy trình nguồn. Lab ưu tiên exclude theo nhánh để người review nhìn được phạm vi từ Application.

Không nhầm với một annotation hook Skip ở resource: bỏ file khỏi nguồn và có resource được diễn giải theo hành vi sync là hai thời điểm khác nhau.

## 9. Thay phạm vi nguồn có thể thay tài nguyên cần prune

Một file bị exclude hoặc nằm ngoài phạm vi recurse/path sẽ không còn đóng góp object vào desired state. Nếu resource đó đã được Application quản lý và triển khai trước đó, nó có thể xuất hiện như tài nguyên cần prune. Bỏ khỏi bộ lọc không đồng nghĩa “giữ resource nhưng thôi theo dõi nó một cách an toàn”.

Prune khi sync có thể xóa resource không còn trong nguồn. Nếu automated sync có prune được bật, một thay đổi filter có thể dẫn tới xóa tự động theo policy; nếu chưa prune, resource cũ có thể còn live và ứng dụng vẫn có khác biệt. Hãy review diff và policy trước khi thu hẹp tập nguồn. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Ví dụ bạn đã sync Deployment của lab, rồi đổi `recurse` về false: Deployment nằm trong thư mục con không còn ở desired set. Đó là thay đổi có ý nghĩa vận hành, dù file deployment trong Git chưa bị xóa một ký tự nào.

Trong lab đang chỉ render, bạn có thể so các tập nguồn mà chưa tạo/xóa workload. Với ứng dụng thật, phải đánh giá cả trạng thái live, ownership, tài nguyên có dữ liệu và các lựa chọn sync trước khi thay.

## 10. Kiểm chứng cấu hình cuối trước khi triển khai

Chọn một cấu hình cuối, chẳng hạn:

```yaml
directory:
  recurse: true
  include: '{configmap.yaml,service.yaml,workloads/*.yaml}'
```

Lưu ở nguồn quản lý Application, xác nhận revision Git của workload và đọc lại:

```bash
argocd app get directory-lab --app-namespace argocd --refresh
argocd app manifests directory-lab --app-namespace argocd
argocd app diff directory-lab --app-namespace argocd
```

Diff so trạng thái target và live, giúp bạn thấy tài nguyên thêm, đổi hoặc có thể bị gỡ. Một mã thoát khác 0 của lệnh diff có thể biểu diễn có khác biệt, nên đọc nội dung/message trước khi kết luận là render thất bại. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/)

Ghi lại bằng chứng:

- Repository, commit/ref đã kiểm chứng và `source.path`.
- Giá trị recurse, include và exclude thực tế trên Application.
- Tập kind/namespace/name mong đợi và tập đầu ra Argo CD.
- Những tài nguyên thêm hoặc có thể cần prune so với live.
- Policy hiện tại và kết luận liệu có sẵn sàng sync hay còn lỗi.

Nếu tiếp tục sync lab, chỉ thực hiện sau khi đã xác nhận đúng ba resource, đúng cluster/namespace và các manifest phù hợp với môi trường. Sau sync còn cần kiểm tra operation, workload và khả năng phục vụ; render đúng phạm vi chỉ là một phần của kiểm chứng triển khai.

Đặt tiền tố file như `00-configmap.yaml` có thể giúp con người đọc repository, nhưng không phải cách khai báo phụ thuộc hay thứ tự sync. Khi cần điều phối theo giai đoạn, dùng cơ chế phases/waves phù hợp thay vì trông đợi thứ tự duyệt file hoặc cây thư mục. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

## 11. Khoanh vùng lỗi theo biểu hiện

| Biểu hiện | Hướng kiểm tra |
| --- | --- |
| Không có Deployment trong đầu ra | Nó có nằm trong thư mục con khi recurse còn false không? |
| Bật recurse nhưng vẫn thiếu file | Include/exclude, đuôi file, path tương đối, skip directive và commit remote |
| Render thêm resource ví dụ | Phạm vi path quá rộng hoặc thiếu exclude/include rõ ràng |
| Pattern không khớp | Dùng regex/Git pathspec nhầm, thêm prefix source.path hoặc shell đã mở rộng glob |
| Một file khớp include nhưng không xuất hiện | Kiểm tra nó có khớp exclude và có thực sự được duyệt không |
| Lỗi khi quét file YAML | Cú pháp, cấu trúc manifest, YAML không phục vụ Kubernetes hoặc file chưa được lọc |
| Lỗi Helm/Kustomize trong directory | Chọn bộ render phù hợp và xem lại phạm vi thư mục |
| Có file trên laptop nhưng Argo CD chưa thấy | Commit/push, ref đang đọc, path và refresh |
| Resource live trở thành cần prune | Filter/path/recurse mới có loại resource từng quản lý không? |
| Cấu hình đổi rồi quay về | Application đang được Git/ApplicationSet hoặc công cụ khác quản lý |

Bạn nên giải thích được vì sao cùng một cây Git có thể tạo tập 2, 3 hoặc 4 tài nguyên khi cấu hình directory thay đổi, và vì sao thu hẹp filter có thể dẫn tới xóa tài nguyên đã triển khai. Khi chọn phạm vi nhỏ, dự đoán được tập file và kiểm chứng manifest thực tế, bạn có thể dùng directory source một cách rõ ràng và kiểm soát được tác động của đệ quy.
