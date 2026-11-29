# Chuẩn hóa metadata để hỗ trợ truy vết, vận hành và phân bổ chi phí

## 1. Vì sao metadata là một phần của vận hành Kubernetes?

Khi có hàng trăm Deployment, Pod, Service và namespace, câu hỏi vận hành không chỉ là “Pod nào đang lỗi?” mà còn là:

- Workload này thuộc **dịch vụ, đội và môi trường** nào?
- Từ một cảnh báo trên Pod, có thể tìm được Deployment, runbook và người phụ trách hay không?
- Bao nhiêu tài nguyên CPU/RAM đang được yêu cầu, sử dụng hoặc để nhàn rỗi theo từng nhóm?
- Khi một nhóm đổi chủ sở hữu dịch vụ, dashboard, policy, bộ thu thập metrics và báo cáo chi phí có nhận ra thay đổi ấy nhất quán không?

Kubernetes cung cấp `labels` và `annotations` trong `metadata` để gắn thông tin có cấu trúc. Tổ chức cần **quy ước chung, điểm kiểm tra và vòng đời cập nhật metadata** thì thông tin này mới đủ tin cậy để dùng trong truy vết, phân tích sự cố, phân quyền vận hành và phân bổ chi phí.

Bài học thuộc chương **Namespace và metadata** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Phạm vi thực hành gắn với việc triển khai, cập nhật, giám sát và khắc phục sự cố Pod, Deployment, Service; đồng thời làm nền cho scheduling, networking, storage, RBAC và autoscaling theo nguyên tắc **trạng thái mong muốn**.

Sau bài học, bạn có thể:

1. Phân biệt `labels`, `annotations`, `namespace` và `ownerReferences`; hiểu đâu là nguồn thông tin, đâu là cơ chế điều khiển Kubernetes.
2. Thiết kế bộ khóa và giá trị metadata có quy tắc đặt tên, mức bắt buộc, độ ổn định và người chịu trách nhiệm duy trì.
3. Áp dụng metadata nhất quán trên Namespace, Deployment, **Pod template** và Service, đồng thời tránh làm hỏng selector.
4. Dùng `kubectl` để lọc đối tượng, tìm workload thiếu thông tin, đối chiếu trạng thái và truy dấu dịch vụ.
5. Giải thích cách metadata hỗ trợ **showback/chargeback** chi phí, cũng như giới hạn của việc quy đổi requests và usage thành chi phí.
6. Đưa ra quy trình kiểm tra, thay đổi và dọn dẹp metadata an toàn trên cluster thực hành.

> **Nguyên tắc chính:** Metadata có ích khi được định nghĩa như một **hợp đồng dữ liệu** giữa người phát triển, đội vận hành, nền tảng giám sát, bộ máy policy và hệ thống phân bổ chi phí. Một nhãn viết đúng cú pháp nhưng sai chủ sở hữu vẫn có thể dẫn đến xử lý sự cố hoặc báo cáo chi phí sai.

## 2. Namespace, label, annotation và owner reference khác nhau thế nào?

| Thành phần | Vai trò | Ví dụ | Có tự tạo tác động điều phối không? |
| --- | --- | --- | --- |
| `Namespace` | Phạm vi tên cho đa số resource namespaced và điểm áp dụng nhiều chính sách | `orders-lab` | Namespace tự nó không cách ly mạng hoặc phân tách hóa đơn |
| `metadata.labels` | Các cặp khóa–giá trị ngắn, có thể được **label selector** chọn | `org.example.com/team: platform` | **Có thể** ảnh hưởng Service, Deployment, NetworkPolicy, scheduling và công cụ chọn đối tượng nếu được tham chiếu |
| `metadata.annotations` | Siêu dữ liệu dạng chuỗi, thường phục vụ mô tả, URL, công cụ hoặc quy trình | `org.example.com/runbook-url: https://…` | Không được chọn bằng Kubernetes label selector; một số controller có thể diễn giải annotation cụ thể |
| `metadata.ownerReferences` | Khai báo quan hệ sở hữu do Kubernetes sử dụng cho garbage collection và một số controller | Pod → ReplicaSet, ReplicaSet → Deployment | Có ý nghĩa vòng đời/garbage collection, khác hẳn “người phụ trách” trong label |
| `metadata.name` và `uid` | Nhận dạng tài nguyên; `uid` phân biệt các lần tạo cùng tên | `web-abc123`, UID | Không phải trường thích hợp để mã hóa team, cost center hoặc thông tin runbook |

**Không nhầm hai nghĩa “owner”:** `org.example.com/team=platform` là nhãn quản trị quy ước ai chịu trách nhiệm vận hành; `metadata.ownerReferences` là quan hệ chủ–con kỹ thuật giữa các Kubernetes object. Gắn một nhãn `owner` **không** khiến Kubernetes tự xóa workload khi một object khác bị xóa và **không** cấp quyền RBAC cho người được ghi tên.

### 2.1. Namespace không tự truyền labels xuống workload

Một namespace có thể có:

```yaml
metadata:
  name: orders-lab
  labels:
    org.example.com/environment: lab
    org.example.com/team: platform
    org.example.com/cost-center: cc-42
```

Khi tạo Deployment trong namespace này, Kubernetes **không tự động sao chép** ba label ấy lên Deployment, ReplicaSet hay Pod. Muốn chúng xuất hiện trên workload, bạn phải khai báo ở đúng nơi, dùng manifest/template công cụ triển khai hoặc áp dụng mutation policy đã được thiết kế.

Điều này quyết định độ chính xác báo cáo: bộ thu thập có thể lấy cost center từ label Pod, từ namespace, hoặc từ quy tắc ưu tiên giữa hai nguồn. Quy tắc đó **phải được công bố**, không thể giả định các nguồn tự đồng bộ.

### 2.2. Namespace cũng không phải ranh giới bảo mật tuyệt đối

Namespace tạo phạm vi cho nhiều đối tượng và hỗ trợ RoleBinding, ResourceQuota, LimitRange, NetworkPolicy. Tuy nhiên:

- Nhiều node, PersistentVolume và tài nguyên cluster-scoped được dùng chung giữa namespaces.
- NetworkPolicy phải tồn tại, được CNI hỗ trợ và chọn đúng Pod/namespace để hạn chế lưu lượng.
- RBAC, admission policy, cấu hình ServiceAccount và ranh giới cluster vẫn cần được thiết kế riêng.
- Gắn label `environment: prod` hoặc `cost-center: cc-42` **không tự triển khai** hạn mức tài nguyên, NetworkPolicy hay chính sách phân quyền.

Tương tự, một bộ thu thập chi phí sẽ không tự hiểu giá tiền chỉ nhờ việc nhìn thấy label.

## 3. Thiết kế taxonomy metadata dùng chung

Một chuẩn metadata nên trả lời đồng thời: **đối tượng là gì, thuộc ai, ở đâu, được quản lý bởi hệ thống nào và liên hệ tài liệu nào?**

### 3.1. Tận dụng các nhãn khuyến nghị của Kubernetes

Kubernetes khuyến nghị nhóm nhãn bắt đầu bằng `app.kubernetes.io/`:

| Khóa | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `app.kubernetes.io/name` | Tên ứng dụng mang tính ổn định | `web` |
| `app.kubernetes.io/instance` | Định danh một lần triển khai/instance cụ thể | `orders-web-lab` |
| `app.kubernetes.io/component` | Thành phần kiến trúc | `frontend` |
| `app.kubernetes.io/part-of` | Hệ thống/ứng dụng lớn hơn | `orders` |
| `app.kubernetes.io/version` | Phiên bản ứng dụng được đội phát hành quản lý | `demo-1` |
| `app.kubernetes.io/managed-by` | Công cụ chịu trách nhiệm quản lý object | `kubectl`, `Helm` |

Những nhãn này chỉ có ích nếu giá trị phản ánh thực tế. Chẳng hạn, không đặt `managed-by: gitops` cho một object hoàn toàn không được GitOps quản lý. Không dùng phiên bản ứng dụng để thay thế tên instance ổn định trong Service selector.

### 3.2. Bổ sung nhãn thuộc quản trị tổ chức

Đội nền tảng nên thống nhất một prefix DNS thuộc **tên miền do tổ chức sở hữu**. Bài thực hành dùng `org.example.com/` làm prefix minh họa; phải thay bằng miền hợp lệ do tổ chức kiểm soát khi triển khai thực tế.

| Khóa mẫu | Mục đích | Ví dụ | Khuyến nghị |
| --- | --- | --- | --- |
| `org.example.com/environment` | Phân biệt môi trường | `dev`, `staging`, `prod`, `lab` | Danh sách giá trị cố định |
| `org.example.com/team` | Nhóm vận hành chịu trách nhiệm | `platform`, `payments` | Dùng mã nhóm được quản lý tập trung |
| `org.example.com/cost-center` | Đầu mối phân bổ chi phí | `cc-42` | Dùng mã hợp lệ từ hệ thống tài chính |
| `org.example.com/service` | Mã dịch vụ dùng trong inventory/monitoring | `orders-web` | Khớp service catalog |
| `org.example.com/criticality` | Mức độ quan trọng phục vụ ưu tiên xử lý | `low`, `medium`, `high` | Không dùng giá trị tự do |
| `org.example.com/data-class` | Phân loại dữ liệu ở mức nhóm chính sách | `public`, `internal`, `restricted` | Không chứa chi tiết dữ liệu nhạy cảm |

Chỉ nên chọn các trường thực sự có hệ thống sử dụng và có người chịu trách nhiệm cập nhật. Quá nhiều nhãn “bắt buộc” nhưng không được quản lý thường tạo dữ liệu trống hoặc giá trị giả để vượt kiểm tra.

### 3.3. Annotations dành cho thông tin mô tả không cần selector

Các ví dụ hợp lý:

```yaml
metadata:
  annotations:
    org.example.com/runbook-url: "https://docs.example.com/runbooks/orders-web"
    org.example.com/repository-url: "https://git.example.com/apps/orders-web"
    org.example.com/change-reference: "LAB-001"
    org.example.com/description: "Frontend demo phục vụ bài lab namespace và metadata"
```

Dùng annotation cho URL và mô tả dài; dùng label cho trường ngắn có mục đích lọc, nhóm, hoặc selector.

**Không lưu** mật khẩu, API token, dữ liệu cá nhân hoặc nội dung Secret trong cả label lẫn annotation. Người có quyền đọc metadata có thể nhìn thấy các trường này; nhiều pipeline còn đẩy chúng sang logs, metrics, inventory và hệ thống tìm kiếm.

### 3.4. Quy tắc cú pháp và độ ổn định

- Một khóa label có **phần tên** tối đa 63 ký tự và **prefix DNS tùy chọn** dài tối đa 253 ký tự, ngăn bởi `/`. Tên phải bắt đầu/kết thúc bằng ký tự chữ hoặc số; ở giữa có thể dùng `-`, `_`, `.`.
- Giá trị label dài tối đa 63 ký tự, có thể rỗng; giá trị không rỗng phải bắt đầu/kết thúc bằng chữ hoặc số, có thể dùng `-`, `_`, `.` ở giữa.
- Khóa annotation có cú pháp tên/prefix tương tự label; **giá trị annotation** là chuỗi linh hoạt hơn và không phù hợp dùng làm selector. Tổng kích thước annotations của một object có giới hạn (thông thường 256 KiB).
- Các prefix hệ thống như `kubernetes.io/` và `k8s.io/` được dành cho các thành phần Kubernetes. Dùng prefix của tổ chức cho chính sách nội bộ.
- Giá trị dành cho lọc, phân nhóm và tính chi phí nên **ít biến động và có cardinality thấp**. Không gắn request ID, timestamp, trace ID hoặc SHA độc nhất của từng lần gọi làm label chi phí/metrics cho mọi Pod.

**Ổn định selector:** Chọn khóa `app.kubernetes.io/name` và `app.kubernetes.io/instance` để biểu diễn identity workload trong Service và Deployment selector. Tránh đặt `version`, `team` hoặc `cost-center` vào selector bắt buộc nếu những giá trị ấy có thể đổi theo thời gian: đổi tên đội hay cost center không nên khiến Service mất endpoint hoặc rollout không hợp lệ.

## 4. Xây dựng “hợp đồng metadata” để mọi đội áp dụng giống nhau

Một schema cần định nghĩa không chỉ tên khóa mà còn **mức bắt buộc, phạm vi, nguồn giá trị, người kiểm soát và quy tắc cập nhật**.

| Trường | Namespace | Deployment | Pod template | Service | Nguồn chuẩn |
| --- | --- | --- | --- | --- | --- |
| `org.example.com/environment` | Bắt buộc | Bắt buộc | Bắt buộc | Khuyến nghị | Registry môi trường/cluster |
| `org.example.com/team` | Bắt buộc | Bắt buộc | Bắt buộc | Khuyến nghị | Service catalog |
| `org.example.com/cost-center` | Bắt buộc | Bắt buộc | Bắt buộc | Khuyến nghị | Bảng mã tài chính |
| `org.example.com/service` | Không luôn phù hợp | Bắt buộc | Bắt buộc | Khuyến nghị | Service catalog |
| `app.kubernetes.io/name` | Không bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc | Tên ứng dụng |
| `app.kubernetes.io/instance` | Không bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc | Tên lần triển khai |
| `app.kubernetes.io/version` | Không phù hợp cho namespace đa ứng dụng | Khuyến nghị | Khuyến nghị | Tùy nhu cầu | Pipeline phát hành |
| `org.example.com/runbook-url` (annotation) | Tùy trường hợp | Khuyến nghị | Không mặc định | Tùy nhu cầu | Kho tài liệu vận hành |

Đây là **schema minh họa**, không phải yêu cầu mặc định của Kubernetes. Các tổ chức có namespace dùng chung cho nhiều đội phải xác định rõ ý nghĩa nhãn `team` và `cost-center` ở cấp namespace, tránh quy toàn bộ chi phí về một nhóm khi có nhiều chủ sở hữu workload.

Quy tắc hữu ích:

1. Một khóa có **một nguồn sự thật** rõ ràng: team từ service catalog, cost center từ hệ thống tài chính, release version từ pipeline.
2. Giá trị được chuẩn hóa chữ thường và dấu gạch nối; không trộn `Platform`, `platform-team` và `platform` nếu cùng một nhóm.
3. Thay đổi chủ sở hữu/cost center phải có ngày hiệu lực để báo cáo lịch sử không bị diễn giải lại tùy tiện.
4. Nếu thiếu hoặc không xác minh được metadata, gắn trạng thái **unallocated/unknown** trong báo cáo và tạo công việc sửa; không tự gán giá trị đoán.
5. Metadata trên Pod template phải được quản lý cùng Deployment manifest, vì các Pod mới sinh ra lấy labels từ template.

## 5. Manifest mẫu: Namespace, Deployment và Service đồng bộ metadata

Bài lab dùng namespace `orders-lab` và một web server nginx thử nghiệm. Các giá trị `org.example.com`, mã cost center, runbook và tên team đều là ví dụ giả lập.

Trước khi tạo tệp, xác nhận cluster thực hành và context. Các câu lệnh bên dưới giả định đã có context `kind-lab-k8s`; thay bằng context **cluster lab/dev được cho phép**, tuyệt đối không mặc định đó là production.

Lưu manifest dưới tên `metadata-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-lab
  labels:
    org.example.com/environment: lab
    org.example.com/team: platform
    org.example.com/cost-center: cc-42
  annotations:
    org.example.com/description: "Namespace dành riêng cho bài thực hành metadata"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: orders-lab
  labels:
    app.kubernetes.io/name: web
    app.kubernetes.io/instance: orders-web-lab
    app.kubernetes.io/part-of: orders
    app.kubernetes.io/component: frontend
    app.kubernetes.io/managed-by: kubectl
    org.example.com/environment: lab
    org.example.com/team: platform
    org.example.com/cost-center: cc-42
    org.example.com/service: orders-web
  annotations:
    org.example.com/runbook-url: "https://docs.example.com/runbooks/orders-web"
    org.example.com/change-reference: "LAB-001"
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: web
      app.kubernetes.io/instance: orders-web-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: web
        app.kubernetes.io/instance: orders-web-lab
        app.kubernetes.io/part-of: orders
        app.kubernetes.io/component: frontend
        app.kubernetes.io/version: demo-1
        org.example.com/environment: lab
        org.example.com/team: platform
        org.example.com/cost-center: cc-42
        org.example.com/service: orders-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: orders-lab
  labels:
    app.kubernetes.io/name: web
    app.kubernetes.io/instance: orders-web-lab
    app.kubernetes.io/part-of: orders
    org.example.com/environment: lab
    org.example.com/team: platform
    org.example.com/cost-center: cc-42
    org.example.com/service: orders-web
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: web
    app.kubernetes.io/instance: orders-web-lab
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
```

### 5.1. Ba vị trí metadata của Deployment

Đặc biệt cần phân biệt:

1. `Deployment.metadata.labels` mô tả **đối tượng Deployment**; hữu ích khi `kubectl get deployments -l ...` và khi inventory thu thập Deployment.
2. `Deployment.spec.template.metadata.labels` mô tả **Pod sinh ra từ Deployment**; những label này mới xuất hiện khi gọi `kubectl get pods -l ...`, và Service/NetworkPolicy thường dùng chúng để chọn Pod.
3. `Deployment.spec.selector.matchLabels` xác định **nhóm Pod thuộc Deployment**; selector phải khớp labels trên Pod template. Trong `apps/v1`, selector của Deployment là trường **bất biến sau khi tạo**. Vì vậy không thiết kế selector dựa trên trường tổ chức dễ đổi như cost center.

Sửa metadata trên Deployment ở cấp ngoài không bảo đảm sửa metadata trên Pod đang chạy. Ngược lại, sửa label trong Pod template có thể thay Pod template hash và kích hoạt rollout mới. Nếu thay label được Service chọn mà chưa điều chỉnh selector phù hợp, lưu lượng có thể không còn backend.

### 5.2. Tạo tài nguyên có kiểm tra

Trước tiên xác minh context và API endpoint:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s apply --dry-run=client -f metadata-lab.yaml
```

Lệnh `--dry-run=client` kiểm tra bước đầu mà không tạo tài nguyên. **Lưu ý:** manifest gồm cả Namespace và các object thuộc namespace đó. Nếu chạy `--dry-run=server` cho toàn bộ file khi namespace còn chưa tồn tại, API server có thể từ chối Deployment/Service vì Namespace được dry-run **không được lưu lại**.

Khi đã xác nhận đúng cluster lab, tên namespace chưa được dùng cho mục đích khác và có quyền tạo tài nguyên, hãy tạo namespace trước, rồi mới chạy server-side dry-run trên toàn bộ manifest:

```bash
kubectl --context=kind-lab-k8s create namespace orders-lab
kubectl --context=kind-lab-k8s apply --dry-run=server -f metadata-lab.yaml
kubectl --context=kind-lab-k8s apply -f metadata-lab.yaml
kubectl --context=kind-lab-k8s -n orders-lab rollout status deployment/web --timeout=180s
kubectl --context=kind-lab-k8s -n orders-lab get deployments,pods,services -o wide
```

Nếu namespace đã tồn tại, dừng ở bước tạo và xác minh quyền sở hữu trước khi dùng lại; không coi lỗi `AlreadyExists` là lý do để ghi đè. Lệnh `--dry-run=server` yêu cầu API server kiểm tra manifest nhưng không lưu thay đổi từ lệnh đó; nó có thể thất bại vì quyền, admission policy hoặc giới hạn môi trường. Dry-run thành công cũng không chứng minh tổ chức đã cài đầy đủ policy về cost center. Nếu registry container không truy cập được hoặc thiếu tài nguyên, rollout vẫn có thể thất bại dù manifest hợp lệ; hãy xét riêng tình trạng Pod.

### 5.3. Xác minh Service chọn đúng Pod

```bash
kubectl --context=kind-lab-k8s -n orders-lab get pods \
  -l app.kubernetes.io/name=web,app.kubernetes.io/instance=orders-web-lab
kubectl --context=kind-lab-k8s -n orders-lab get service web -o yaml
kubectl --context=kind-lab-k8s -n orders-lab get endpointslices \
  -l kubernetes.io/service-name=web
```

Các lệnh trên viết theo cú pháp nối dòng của Bash; trong PowerShell, đặt mỗi lệnh trên **một dòng** hoặc dùng cú pháp nối dòng riêng của PowerShell. Kỳ vọng hai Pod thử nghiệm có đúng các label identity; EndpointSlice của Service có endpoint sẵn sàng khi backend khỏe mạnh.

**Điểm cần chú ý:** Các label `org.example.com/team` và `org.example.com/cost-center` dùng để truy vết và phân bổ chi phí, **không thuộc `Service.spec.selector`** trong ví dụ. Nhờ vậy thay đổi cost center có thể được quản lý độc lập với điều kiện định tuyến Service.

## 6. Dùng metadata để truy vết và điều tra sự cố

### 6.1. Chọn tài nguyên theo team, service và môi trường

```bash
kubectl --context=kind-lab-k8s get namespaces \
  -l org.example.com/environment=lab
kubectl --context=kind-lab-k8s -n orders-lab get deployments \
  -l org.example.com/team=platform
kubectl --context=kind-lab-k8s -n orders-lab get pods \
  -l org.example.com/service=orders-web
kubectl --context=kind-lab-k8s -n orders-lab get pods \
  -L org.example.com/team,org.example.com/cost-center
```

Dấu `-l` dùng **label selector**. Với selector dấu phẩy, các điều kiện được kết hợp theo logic **AND**. `-L` chỉ thêm các cột giá trị label vào bảng hiển thị.

Khi có quyền đọc nhiều namespace, có thể tra toàn cluster:

```bash
kubectl --context=kind-lab-k8s get pods -A \
  -l org.example.com/team=platform,org.example.com/environment=lab
```

Nếu Role chỉ cho phép đọc một namespace, lệnh `-A` có thể bị `Forbidden`. Metadata không cấp thêm quyền: truy vấn vẫn tuân theo RBAC và admission/authorization của cluster.

### 6.2. Tìm đối tượng thiếu nhãn

Kubernetes label selector hỗ trợ điều kiện **khóa không tồn tại**:

```bash
kubectl --context=kind-lab-k8s -n orders-lab get pods \
  -l '!org.example.com/cost-center'
kubectl --context=kind-lab-k8s -n orders-lab get deployments \
  -l '!org.example.com/team'
```

Dấu nháy đơn bao quanh selector giúp shell không diễn giải ký tự `!` ngoài ý muốn; nếu shell/platform có quy tắc khác, điều chỉnh quote cho đúng. Kết quả không có object chỉ chứng minh **trong phạm vi truy vấn hiện tại** không tìm thấy object thiếu khóa, chưa chứng minh giá trị nhãn là hợp lệ hoặc nhất quán với nguồn dữ liệu chuẩn.

Ngoài “có hay không”, một quy trình kiểm tra nên phát hiện:

- `team` đúng cú pháp nhưng không tồn tại trong service catalog.
- `cost-center` sai mã, đã ngừng sử dụng hoặc không còn liên kết với team.
- Label trên Deployment có nhưng không có trên Pod template.
- Namespace bị đổi chủ sở hữu nhưng Pod cũ chưa được tạo lại/cập nhật.
- Hai người quản lý cùng ghi đè nhãn khác nhau khiến báo cáo dao động.

### 6.3. Từ cảnh báo Pod đến dịch vụ cần xử lý

Giả sử monitor báo Pod trong `orders-lab` tiêu thụ CPU cao hoặc restart nhiều. Trình tự điều tra:

1. Đọc `kubectl get pod -o yaml` để biết nhãn team, service, instance, namespace và `ownerReferences`.
2. Đọc `kubectl describe pod`, sự kiện và log của container được phép truy cập.
3. Theo quan hệ Pod → ReplicaSet → Deployment, kiểm tra cấu hình mong muốn, rollout và Pod template.
4. Đọc annotation runbook trên Deployment hoặc tra service catalog bằng `org.example.com/service`.
5. Dùng label service/team thống nhất để lọc metrics và log trong hệ thống giám sát, đồng thời kiểm tra xem dữ liệu telemetry có thực sự mang các thuộc tính đó hay không.

Ví dụ đọc object:

```bash
kubectl --context=kind-lab-k8s -n orders-lab get pods \
  -l org.example.com/service=orders-web -o wide
kubectl --context=kind-lab-k8s -n orders-lab describe deployment web
kubectl --context=kind-lab-k8s -n orders-lab get deployment web -o yaml
kubectl --context=kind-lab-k8s -n orders-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Giới hạn:** Nhãn Kubernetes không tự đưa team/service vào log line hoặc distributed trace. Muốn truy vết xuyên service, cần cấu hình exporter, logging agent, metrics pipeline và telemetry attributes (ví dụ OpenTelemetry) tương ứng. Ngay cả khi metadata nhất quán, bạn vẫn cần trace ID/correlation ID **trong hệ thống tracing**, không sử dụng trace ID từng request làm Kubernetes label.

## 7. Phân bổ chi phí: metadata là khóa ghép, không phải công thức tính tiền

### 7.1. Các thành phần của chi phí Kubernetes

Một báo cáo chi phí có thể gồm:

| Nhóm chi phí | Nguồn đo/cước điển hình | Khó khăn khi quy về workload |
| --- | --- | --- |
| Compute node: CPU/RAM | Cước VM/node, reserved/spot, hóa đơn cloud | Nhiều Pod cùng node; phần capacity chưa được yêu cầu cần quy tắc phân bổ |
| Storage | PVC/PV, disk và snapshot, dung lượng/time sử dụng | PV/PVC có thể tách vòng đời khỏi Pod; chi phí snapshot/backup cần theo dõi riêng |
| Networking | Load balancer, egress, NAT, ingress | Lưu lượng có thể phục vụ nhiều Service/team hoặc không đo được đến từng Pod |
| Control plane và shared platform | Phí managed control plane, logging, monitoring, DNS | Shared overhead cần phân bổ theo quy tắc minh bạch |
| Workload đặc thù | GPU, license, service thương mại | Không thể suy toàn bộ giá từ CPU/RAM request |

Kubernetes **không có cơ chế mặc định** tính hóa đơn và phân bổ đầy đủ các mục trên cho từng label. Các công cụ phân bổ chi phí như OpenCost/Kubecost hoặc pipeline nội bộ kết hợp metadata, metrics, giá hạ tầng và các quy tắc kế toán.

### 7.2. Chọn đơn vị tính và quy tắc ghép metadata

Một pipeline phổ biến:

```mermaid
flowchart LR
    inv["Kubernetes API: namespace, labels, ownerRefs"] --> join["Ghép workload và owner"]
    met["Metrics: requests, usage, thời gian"] --> join
    bill["Giá node, storage, network, shared costs"] --> calc["Cost model"]
    join --> calc
    catalog["Service catalog: team, cost-center, ngày hiệu lực"] --> calc
    calc --> alloc["Allocated: team/service/cost center"]
    calc --> idle["Unallocated & shared: công bố riêng"]
    alloc --> report["Báo cáo showback/chargeback"]
    idle --> report
```

Cần xác định rõ:

- **Granularity:** Pod theo phút/giờ, Deployment, namespace, cluster, team hay cost center?
- **Cost basis:** phân bổ theo CPU/RAM **requests**, theo **usage** đo được, hay kết hợp? Requests thể hiện năng lực dành riêng, còn usage thể hiện mức tiêu thụ thực tế; chúng không thay thế hoàn toàn nhau.
- **Nguồn owner:** lấy trực tiếp từ Pod template labels nếu hợp lệ; chỉ fallback sang namespace khi **quy tắc được duyệt**; thiếu cả hai thì xếp `unallocated`.
- **Thời gian:** cost center thay đổi trong tháng phải được ghi nhận theo khoảng hiệu lực; nếu chỉ đọc nhãn hiện tại thì lịch sử có thể bị quy nhầm.
- **Shared/idle:** phí cluster, node dư công suất, hệ thống quan sát dùng chung và networking được phân bổ hoặc báo cáo riêng bằng quy tắc rõ ràng.
- **Kiểm toán:** báo cáo cần lưu nguồn cước, thời gian tính, phiên bản schema và tỷ lệ thiếu metadata.

### 7.3. Ví dụ tính cost allocation đơn giản

Giả sử **một node chạy đủ 24 giờ** có chi phí compute **120 USD/ngày**, quy ước chia thành:

- **80 USD/ngày** cho 8 vCPU (10 USD/vCPU/ngày).
- **40 USD/ngày** cho 32 GiB RAM (1,25 USD/GiB/ngày).

Giả định chỉ có hai team và không overcommit tài nguyên, yêu cầu cố định trong 24 giờ:

| Thành phần | Team A | Team B | Chưa được yêu cầu |
| --- | ---: | ---: | ---: |
| CPU requests | 2 vCPU | 4 vCPU | 2 vCPU |
| Memory requests | 4 GiB | 12 GiB | 16 GiB |
| Phần chi phí CPU | 20 USD | 40 USD | 20 USD |
| Phần chi phí RAM | 5 USD | 15 USD | 20 USD |
| **Tổng** | **25 USD** | **55 USD** | **40 USD** |

Công thức minh họa cho một team:

```text
Chi phí CPU = CPU requested (vCPU) × giá CPU/vCPU/ngày × tỷ lệ thời gian
Chi phí RAM = RAM requested (GiB) × giá RAM/GiB/ngày × tỷ lệ thời gian
Chi phí team = tổng CPU + RAM + các phí storage/network/shared được phân bổ thêm
```

Tổng `25 + 55 + 40 = 120 USD` khớp chi phí compute node trong giả định; 40 USD là phần capacity chưa được yêu cầu. Thực tế phải cân nhắc thời gian Pod hoạt động, cách định giá node, overcommit, giới hạn đo lường, DaemonSet và chi phí shared. Con số này là **bài toán giải thích cơ chế**, không phải giá dịch vụ cloud thực tế.

Nếu Team A có label `org.example.com/cost-center=cc-42`, báo cáo có thể quy phần 25 USD của Team A về `cc-42` theo schema đã duyệt. **Không thể tính ra 25 USD chỉ bằng cách đọc label**: cần thời gian chạy, dữ liệu requests/usage và đơn giá tương ứng.

### 7.4. Vì sao phải giữ nhóm “unallocated”?

Đừng làm báo cáo “đẹp” bằng cách tự gán Pod không có label vào một cost center ngẫu nhiên. Thực hiện:

- Hiển thị số lượng và tỷ lệ chi phí `unallocated` theo ngày/cluster/namespace.
- Gửi danh sách workload chưa có metadata cho đội sở hữu cụm xử lý.
- Đặt mục tiêu tăng độ bao phủ metadata và đo tỷ lệ sai mã theo service catalog.
- Công bố quy tắc fallback namespace/workload và quy tắc phân bổ shared cost.

**Showback** giúp đội nhìn chi phí được ước tính/quy về họ để tối ưu; **chargeback** là quá trình hạch toán hay thu tiền nội bộ nên cần độ chính xác, kiểm toán và phê duyệt công thức cao hơn.

## 8. Kết nối metadata với scheduling, networking, storage và RBAC

Metadata không chỉ phục vụ tìm kiếm. Khi được các đối tượng khác tham chiếu, labels có thể ảnh hưởng trực tiếp đến hành vi cụm.

| Thành phần | Label có thể tham gia thế nào? | Rủi ro nếu thay đổi tùy tiện |
| --- | --- | --- |
| Deployment | `spec.selector.matchLabels` xác định Pod thuộc Deployment | Selector `apps/v1` bất biến; Pod template không khớp selector làm manifest bị từ chối |
| Service | `spec.selector` chọn Pod endpoint | Thay nhãn identity có thể khiến Service hết backend |
| NetworkPolicy | `podSelector` và `namespaceSelector` chọn phạm vi policy | Đổi nhãn có thể mở/chặn lưu lượng ngoài ý muốn |
| PodDisruptionBudget | `spec.selector` chọn Pod được bảo vệ | Đổi nhãn có thể làm số Pod được PDB bảo vệ sai lệch |
| Scheduling | `nodeSelector`, node affinity và labels trên node xác định vị trí Pod | Sai label node dẫn đến `Pending` hoặc đặt workload sai zone |
| Monitoring/alerting | Collector và dashboard gom nhóm theo nhãn | Đổi team/service làm mất cảnh báo hoặc thay owner nhận cảnh báo |
| Cost allocation | Pipeline map namespace/Pod labels sang cost center | Metadata thiếu/sai làm chi phí bị quy nhầm |
| RBAC | Truy cập được quyết định bởi API authorization trên resource/verb/scope | Nhãn team **không tự cấp quyền** cho team; phải cấu hình Role/Binding |

Kubernetes label selector có ngữ nghĩa điều khiển ở những chỗ như Service, NetworkPolicy và scheduler. Vì vậy phân loại rõ hai nhóm:

- **Identity/control labels:** Dùng làm selector, thiết kế ổn định, đổi cần kiểm tra tác động.
- **Governance/reporting labels:** Team, environment, cost center, service catalog; cần chính xác, được cập nhật có kiểm soát và có lịch sử.

Một key có thể thuộc cả hai mục đích, nhưng chỉ nên chọn như vậy khi chủ sở hữu hiểu và quản lý được ảnh hưởng.

## 9. Bắt buộc, phát hiện sai và bảo trì metadata

### 9.1. Ba lớp kiểm soát

1. **Template/manifest:** Helm chart, Kustomize, GitOps hoặc thư viện IaC có sẵn một bộ khóa thống nhất cho Namespace, workload và Pod template.
2. **CI/lint:** kiểm tra cú pháp, key bắt buộc, danh sách giá trị, mã team/cost center hợp lệ, sự nhất quán giữa các cấp; chặn manifest thiếu thông tin trước khi phát hành.
3. **Admission policy:** khi tổ chức có nhu cầu, cấu hình ValidatingAdmissionPolicy/validating webhook hoặc công cụ policy như Kyverno/Gatekeeper để kiểm tra ở API server. Nếu cần tự thêm nhãn, mutation policy phải có quy tắc source of truth rõ ràng.

Chỉ dùng `kubectl apply --dry-run=server` **không tự đảm bảo** trường team hay cost center là bắt buộc nếu cluster chưa có policy thực thi. Cũng không nên mặc định một admission policy có thể giải quyết mọi cập nhật lịch sử; policy cần đi kèm kế hoạch chuyển đổi resource cũ.

### 9.2. Một bộ kiểm tra trong CI nên bao gồm

| Quy tắc | Ví dụ lỗi cần chặn | Lý do |
| --- | --- | --- |
| Có trường bắt buộc | Pod template thiếu `org.example.com/team` | Không thể truy về đội chịu trách nhiệm |
| Giá trị thuộc danh mục | `team: PlatformTeam` khi chỉ cho phép `platform` | Tránh phân mảnh dashboard |
| Đúng cost center | `cost-center: cc-unknown` | Tránh quy chi phí vào đơn vị không tồn tại |
| Namespace/workload nhất quán theo hợp đồng | Namespace `lab` nhưng Pod `prod` không được cho phép | Dữ liệu môi trường mâu thuẫn |
| Selector khớp Pod template | `instance` trong Deployment selector khác template | Không thể tạo/cập nhật Deployment hợp lệ |
| Label không chứa dữ liệu biến động quá nhanh | Label chứa timestamp/request ID | Cardinality cao và query tốn kém |
| Không chứa bí mật | Annotation chứa token hoặc private key | Metadata có thể bị đọc và xuất sang hệ thống ngoài |
| Mã service có owner hợp lệ | `service: orders-web` không nằm trong catalog | Alerting/escalation thất bại |

### 9.3. Điều chỉnh label khi dịch vụ đổi team

Giả sử `orders-web` chuyển từ team `platform` sang `commerce` và thay cost center. Thực hiện có kiểm soát:

1. Cập nhật service catalog và ghi ngày hiệu lực phân bổ trách nhiệm/chi phí.
2. Sửa cùng một PR nguồn manifest cho Deployment, Pod template và những Service/namespace **thực sự thuộc phạm vi thay đổi**.
3. Kiểm tra các selector đang sử dụng labels, đặc biệt Service, NetworkPolicy và PDB.
4. Chạy lint/policy, `kubectl diff` và dry-run trên môi trường cho phép.
5. Áp dụng qua công cụ quản lý trạng thái mong muốn, quan sát rollout nếu Pod template đổi.
6. Xác nhận Pod mới có nhãn chính xác; các Pod cũ đang kết thúc có thể vẫn mang nhãn cũ, vì vậy pipeline chi phí nên tính theo khoảng thời gian hiệu lực.
7. Kiểm tra dashboard, route cảnh báo và báo cáo cost allocation sau thay đổi.

Đừng tự đổi nhãn live bằng `kubectl label --overwrite` nếu GitOps/Helm đang là nguồn sự thật; thay đổi thủ công dễ bị đồng bộ lại và tạo sai lệch giữa controller, Pod template và báo cáo.

### 9.4. Không dùng patch nhãn như cách khôi phục tùy tiện

Một bản ghi `metadata.labels` của Deployment có thể được cập nhật mà không làm Pod template đổi. Nếu pipeline tính cost theo **Pod label**, báo cáo vẫn thấy owner cũ. Khi cần sửa dữ liệu lịch sử, phải xử lý trong pipeline/reporting theo quyết định có kiểm toán; sửa labels trên Pod đang tồn tại không phải lúc nào cũng phản ánh chính xác chi phí **trước** thời điểm sửa.

## 10. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Cách kiểm chứng |
| --- | --- | --- |
| `kubectl get pods -l org.example.com/team=platform` không có Pod, nhưng Deployment có nhãn | Label chỉ ở `Deployment.metadata`, thiếu ở `spec.template.metadata.labels` | So sánh YAML Deployment và Pod thực tế |
| Service không có EndpointSlice endpoint sẵn sàng | Selector không khớp Pod hoặc Pod chưa Ready | `get service -o yaml`, `get pods --show-labels`, `get endpointslices` |
| Lỗi `Invalid value` khi apply | Key/value vượt giới hạn, ký tự sai cú pháp hoặc selector không khớp template | Đọc thông báo validation và quy tắc nhãn |
| Không cập nhật được Deployment selector | `spec.selector` của Deployment `apps/v1` bất biến | Giữ selector ổn định; nếu cần thiết kế lại, lập kế hoạch thay thế resource |
| Báo cáo chi phí chỉ thấy namespace, thiếu dịch vụ | Collector không dùng Pod template labels hoặc thiếu join với workload owner | Kiểm tra labels trên Pod và cấu hình cost pipeline |
| Chi phí của một nhóm tăng bất thường sau thay đổi | Cost center sai, hiệu lực gắn nhãn thay đổi, quy tắc shared cost đổi | Đối chiếu catalog, timeline thay đổi, giá node, requests/usage |
| Dashboard log không lọc theo `team` | Logging agent không xuất Kubernetes labels làm attributes | Kiểm tra cấu hình metadata enrichment của pipeline |
| NetworkPolicy bắt đầu chặn lưu lượng sau đổi label | Selector của policy dựa vào key/value bị đổi | Đọc NetworkPolicy, namespace/Pod labels và đường đi cần cho phép |
| Label hợp lệ nhưng thiếu trong `kubectl -L` | Label không có trên loại object đang được xem | Kiểm tra đúng resource và đúng cấp metadata |
| `403 Forbidden` khi liệt kê nhiều namespace | RBAC không cho list/watch trên scope yêu cầu | Kiểm tra `kubectl auth can-i` với đúng verb và resource |

**Cách điều tra:** Xác định đúng loại object và cấp metadata → đọc selector đang dùng → đối chiếu template và object runtime → kiểm tra policy/thu thập dữ liệu → sửa ở nguồn manifest → quan sát và đo lại. Không vội đổi label cho mọi Pod trong cluster.

## 11. Bài thực hành tổng hợp

### Bài 1 — Phân biệt nhãn ở các cấp

Với `metadata-lab.yaml`, hãy trả lời:

1. Nếu xóa `org.example.com/cost-center` khỏi `Deployment.metadata.labels` nhưng giữ tại `spec.template.metadata.labels`, `kubectl get deployments -l org.example.com/cost-center=cc-42` và `kubectl get pods -l org.example.com/cost-center=cc-42` khác nhau thế nào?
2. Nếu chỉ thêm label `org.example.com/team` lên Namespace, những Pod đã có sẵn có tự nhận nhãn đó không?
3. Vì sao không đưa `org.example.com/cost-center` vào `Service.spec.selector`?

### Bài 2 — Truy vấn phát hiện thiếu nhãn

Trong namespace thực hành, viết các lệnh để:

- Liệt kê Pod theo `org.example.com/service=orders-web`.
- Hiển thị cột team và cost center bên cạnh Pod.
- Tìm Pod không có khóa `org.example.com/cost-center`.
- So sánh thông tin trong Pod và Pod template của Deployment.

Tự giải thích vì sao không có kết quả “thiếu nhãn” chưa đủ chứng minh **mọi giá trị** đều đúng.

### Bài 3 — Tính chi phí có nhóm chưa phân bổ

Dùng ví dụ node 120 USD/ngày ở mục 7.3. Nếu Team B đổi cost center giữa ngày, cần những dữ liệu nào để ghi nhận chi phí trước và sau thời điểm thay đổi? Hãy đề xuất báo cáo gồm phần **allocated**, **idle**, **shared** và **unallocated**, tránh giấu chi phí chưa rõ chủ.

### Bài 4 — Phản biện một quy định metadata

Một đội đề xuất dùng label `org.example.com/request-id` có một giá trị duy nhất cho mọi HTTP request, rồi đưa vào Prometheus metrics labels. Phân tích rủi ro cardinality và đề xuất vị trí đúng cho request ID, trace ID, team, environment, version và runbook URL.

### Dọn dẹp tài nguyên thực hành

Chỉ khi đã xác nhận đang dùng đúng **cluster lab**, namespace `orders-lab` không có tài nguyên cần giữ và không phải production:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace orders-lab --show-labels
kubectl --context=kind-lab-k8s delete namespace orders-lab
```

Việc xóa namespace sẽ yêu cầu xóa **toàn bộ resource namespaced** bên trong, không chỉ Deployment/Service của bài học. Nếu namespace đã được dùng cho công việc khác, không xóa namespace; hãy xóa những object demo đã xác minh sở hữu theo quy trình của cluster.

## 12. Ghi nhớ cốt lõi

- **Label dùng cho lựa chọn, tìm kiếm và phân nhóm; annotation dùng cho mô tả và thông tin không cần selector.** Một số label có thể trực tiếp điều khiển networking, scheduling hoặc vòng đời workload.
- **Namespace labels không tự lan xuống Deployment hoặc Pod.** Cần đặt nhãn vào đúng object, đặc biệt `spec.template.metadata.labels` nếu muốn truy vết Pod và gắn dữ liệu chi phí.
- **Hợp đồng metadata gồm khóa, giá trị, nguồn sự thật, phạm vi, trách nhiệm và thời gian hiệu lực.** Tính nhất quán quan trọng hơn số lượng nhãn.
- **Metadata chỉ là khóa ghép cho chi phí.** Cost allocation cần thêm giá hạ tầng, requests/usage, thời gian và quy tắc xử lý shared/idle/unallocated.
- **Đừng thay đổi selector như thay nhãn báo cáo.** Giữ workload identity ổn định, review Service/NetworkPolicy/PDB trước khi đổi label và thực thi qua nguồn manifest.
- **Đo chất lượng metadata liên tục.** Theo dõi tỷ lệ thiếu, sai mã, sai lệch giữa cấp object và tác động thực tế tới dashboard, incident response, showback/chargeback.

### Tài liệu tham khảo

- [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)
- [Kubernetes: Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/)
- [Kubernetes: Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/)
- [Kubernetes: Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [OpenCost — Documentation](https://opencost.io/docs/)
