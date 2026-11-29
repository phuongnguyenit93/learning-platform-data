# Sử dụng kubectl apply, diff, patch, edit và delete theo mục đích

## Mục tiêu học tập

Trong Kubernetes, một thao tác với `kubectl` có thể chỉ **xem trước thay đổi**, **ghi trạng thái mong muốn**, **sửa ngay một phần đối tượng** hoặc **yêu cầu xóa tài nguyên**. Chọn đúng lệnh giúp triển khai và cập nhật Pod, Deployment, Service một cách có thể kiểm soát; chọn sai có thể khiến ứng dụng bị thay đổi ngoài quy trình, trùng quyền điều khiển hoặc mất workload.

Sau bài này, bạn có thể:

1. Phân biệt mục đích và tác động của `kubectl apply`, `diff`, `patch`, `edit` và `delete`.
2. Kiểm tra `kubeconfig`, context, namespace và quyền RBAC trước khi ghi vào Kubernetes API.
3. Viết và áp dụng manifest Deployment/Service; xem trước thay đổi, kiểm tra rollout và trạng thái quan sát được.
4. Dùng các kiểu patch phù hợp, hiểu tác dụng của field management, server-side apply và các tác nhân như GitOps/HPA.
5. Thực hành sửa và dọn dẹp tài nguyên lab với các bước kiểm tra, tránh tác động ngoài phạm vi dự kiến.

**Ngữ cảnh:** Bài nằm trong phần **kubectl và kubeconfig**, phục vụ lộ trình học Kubernetes theo nguyên tắc trạng thái mong muốn, từ triển khai workload đến giám sát, RBAC, networking, lưu trữ và vận hành an toàn. Các lệnh có thể thay đổi đối tượng thực tế; chỉ chạy trên **cluster/namespace lab** đã xác nhận và được phép thao tác.

## 1. Chọn lệnh dựa trên ý định

| Lệnh | Nên dùng khi | Đặc điểm | Điều cần lưu ý |
|---|---|---|---|
| `kubectl apply -f` | Duy trì cấu hình khai báo từ file, Kustomize hoặc pipeline | Tạo hoặc cập nhật đối tượng để áp dụng các trường được quản lý từ manifest | Có thể xung đột hoặc tương tác với thay đổi do người dùng, HPA, operator, GitOps khác thực hiện. |
| `kubectl diff -f` | Xem trước tác động của lần apply sắp chạy | So sánh đối tượng hiện tại với đối tượng dự kiến sau apply | Không ghi thay đổi vào cluster; có thể cần quyền API và có exit code khác 0 vì có khác biệt. |
| `kubectl patch` | Chỉnh một tập trường nhỏ, có phạm vi rõ | Gửi patch JSON merge, strategic merge hoặc JSON patch tới API | Không biến file nguồn/Git thành cấu hình mới; cần hiểu cách merge các field. |
| `kubectl edit` | Sửa thủ công một đối tượng trực tiếp khi cần can thiệp có kiểm soát | Mở bản YAML trong editor, gửi thay đổi khi lưu | Dễ tạo drift so với Git; concurrent edits có thể gây conflict. |
| `kubectl delete` | Gỡ tài nguyên theo kế hoạch, dọn lab hoặc thay thế đối tượng | Yêu cầu API xóa một hoặc nhiều đối tượng | Phụ thuộc có thể bị xóa theo garbage collection; một số dữ liệu có thể không phục hồi được. |

Một cách chọn nhanh:

~~~mermaid
flowchart TD
    A["Bạn cần làm gì?"]
    B{"Chỉ muốn xem trước?"}
    C["kubectl diff -f"]
    D{"Có manifest là nguồn quản lý?"}
    E["kubectl apply -f"]
    F{"Cần xóa tài nguyên?"}
    G["kubectl delete"]
    H{"Đổi một vài field xác định?"}
    I["kubectl patch"]
    J["kubectl edit<br/>khi cần sửa tương tác"]
    A --> B
    B -->|"Có"| C
    B -->|"Không"| D
    D -->|"Có"| E
    D -->|"Không"| F
    F -->|"Có"| G
    F -->|"Không"| H
    H -->|"Có"| I
    H -->|"Cần sửa tương tác"| J
~~~

Đây là sơ đồ quyết định ban đầu, không phải quy tắc tuyệt đối. Một đội dùng GitOps nên **sửa manifest trong nguồn quản lý** và để bộ điều khiển đồng bộ, thay vì thường xuyên `patch` hay `edit` trên cluster. HPA/operator có thể là chủ sở hữu thực tế của một số trường trong `spec`.

## 2. Kiểm tra kubeconfig, context, namespace và quyền trước khi thay đổi

`kubectl` gửi yêu cầu tới **kube-apiserver** dựa trên `kubeconfig`. Kubeconfig có thông tin cluster, user/credentials và các context liên kết chúng; một context cũng có thể khai báo namespace mặc định. Nếu thiết lập nhiều cluster, cùng một câu lệnh có thể tác động vào môi trường rất khác nhau khi context đổi.

~~~bash
# Xác định nơi lệnh sẽ gửi yêu cầu
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl cluster-info

# Tài nguyên và namespace đang có
kubectl get namespaces
kubectl get deployments -A
~~~

**Cẩn trọng:** lệnh `kubectl config view --raw` có thể in dữ liệu nhạy cảm từ kubeconfig. Không dán token, chứng thư hoặc private key vào ticket, log công khai hoặc tài liệu học. `kubectl config view --minify` vẫn có thể chứa thông tin môi trường, nên chỉ chia sẻ kết quả đã kiểm tra và loại bỏ dữ liệu nhạy cảm.

Khi cần chỉ định chính xác môi trường, có thể dùng:

~~~bash
kubectl --context=TEN_CONTEXT --namespace=TEN_NAMESPACE get deployments
~~~

Thay `TEN_CONTEXT` và `TEN_NAMESPACE` bằng giá trị đã kiểm tra. Cờ `--context` và `--namespace` chỉ áp dụng cho lệnh đang chạy; chúng giúp giảm nhầm lẫn do context/namespace mặc định.

Kiểm tra RBAC trước thao tác ghi:

~~~bash
kubectl auth can-i create deployments.apps --namespace=TEN_NAMESPACE
kubectl auth can-i patch deployments.apps --namespace=TEN_NAMESPACE
kubectl auth can-i update deployments.apps --namespace=TEN_NAMESPACE
kubectl auth can-i delete deployments.apps --namespace=TEN_NAMESPACE
kubectl auth can-i create services --namespace=TEN_NAMESPACE
~~~

`can-i` cho biết đánh giá quyền của request được mô tả trong context hiện tại; nó không đảm bảo thao tác thành công nếu admission policy, quota, schema hoặc ràng buộc hạ tầng khác từ chối.

### Namespace là ranh giới phạm vi lệnh

- Với nhiều đối tượng như Deployment, Pod, Service, chỉ định `-n` để thao tác trong namespace cần thiết.
- Một số tài nguyên như Node, Namespace, ClusterRole là **cluster-scoped**; cờ namespace không làm chúng trở thành namespaced.
- `-A` hoặc `--all-namespaces` rất hữu ích cho việc đọc tổng quan nhưng cũng mở rộng phạm vi. Không kết hợp tùy tiện với thao tác ghi/xóa.
- `--all` trên lệnh delete là lựa chọn có tác động rộng; cần biết chính xác loại đối tượng, namespace và hệ quả.

## 3. Môi trường ví dụ chung: Deployment và Service

Để thấy được khác biệt giữa năm lệnh, dùng **một namespace riêng** tên `kubectl-ops-lab`. Trước khi bắt đầu, xác nhận context đang trỏ tới cluster thực hành và bạn được phép tạo namespace.

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace kubectl-ops-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace lab do quản trị viên cấp và thay tên tương ứng trong tất cả lệnh, manifest dưới đây. Không tự ý dùng namespace của ứng dụng đang phục vụ người dùng.

Tạo file `web.yaml` trong thư mục thực hành trên máy của bạn với nội dung:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kubectl-ops-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: kubectl-ops-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Manifest tạo hai Pod Nginx do Deployment quản lý và Service ClusterIP trỏ tới Pod có nhãn `app: web`. `replicas: 2` là **trạng thái mong muốn**. Thời điểm tạo xong tài nguyên API, hai Pod chưa chắc đã chạy hoặc Ready. Service có IP chưa có nghĩa các backend đã sẵn sàng. Tag `nginx:stable` mang tính minh họa; môi trường cần khả năng tái lập nên dùng phiên bản hoặc digest được kiểm soát.

## 4. `kubectl diff`: xem thay đổi trước khi ghi

Đây thường là bước đầu tiên khi file manifest hoặc cấu hình Kustomize đã thay đổi:

~~~bash
# Kiểm tra yêu cầu và admission trên API server nhưng không lưu tài nguyên
kubectl apply --dry-run=server -f web.yaml

# Xem khác biệt dự kiến giữa lần apply và đối tượng hiện tại
kubectl diff -f web.yaml
~~~

Ở lab mới, `diff` thường thể hiện những đối tượng sẽ được tạo. Sau khi đã áp dụng manifest, thay `spec.replicas` trong file từ `2` thành `3` rồi chạy lại `diff` để nhận diện trường thay đổi.

**Cách hiểu kết quả:**

| Mã thoát của `kubectl diff` | Ý nghĩa thông thường |
|---:|---|
| 0 | Không có khác biệt được phát hiện theo cách so sánh của lệnh. |
| 1 | Có khác biệt dự kiến; đây không tự động là lỗi. |
| Lớn hơn 1 | Có lỗi khi thực hiện so sánh; đọc stderr để xác định nguyên nhân. |

Trong shell hoặc pipeline CI/CD, không gộp exit code 1 với lỗi hệ thống. Đồng thời, việc `diff` trả 0 **không chứng minh trạng thái thực tế của Pod đã khỏe**; đây là công cụ xem trước thay đổi cấu hình.

`kubectl diff` sử dụng phía API để mô phỏng thao tác khai báo; cần quyền đọc và quyền cần thiết để gửi yêu cầu dry-run. Admission webhook không hỗ trợ dry-run đúng cách cũng có thể làm lệnh thất bại.

**Giới hạn quan trọng:** `kubectl diff -f` thể hiện **đối tượng sẽ ra sao nếu apply với cách quản lý trường hiện tại**. Nó không luôn là phép so sánh văn bản thuần túy giữa file YAML và toàn bộ trạng thái live. Đặc biệt với **client-side apply ba chiều**, nếu một trường không đổi trong cấu hình đã áp dụng trước đó nhưng bị một tác nhân khác chỉnh trực tiếp, lần apply có thể không tự ghi đè trường đó; `diff` cũng có thể không báo khác biệt theo trực giác “manifest khác live”. Hãy kiểm tra `kubectl get ... -o yaml`, field ownership và quy trình quản lý cấu hình khi nghi có drift.

## 5. `kubectl apply`: tạo hoặc cập nhật trạng thái mong muốn

Khi đã xem trước và xác định đúng phạm vi:

~~~bash
kubectl apply -f web.yaml
kubectl -n kubectl-ops-lab get deployment,service
kubectl -n kubectl-ops-lab rollout status deployment/web --timeout=180s
kubectl -n kubectl-ops-lab get pods -l app=web -o wide
kubectl -n kubectl-ops-lab get endpointslices -l kubernetes.io/service-name=web
~~~

`apply` gửi manifest đến API server. Phản hồi `created`, `configured` hoặc `unchanged` nói về yêu cầu khai báo được xử lý, **không bảo đảm số Pod mong muốn đã Ready**. `rollout status` cung cấp một mức xác nhận cao hơn cho Deployment, nhưng vẫn cần health check, metrics và kiểm thử ứng dụng nếu mục tiêu là vận hành production.

### Khai báo và cập nhật theo vòng lặp

Mô hình phổ biến:

1. Chỉnh file trong nguồn quản lý (Git hoặc hệ thống cấu hình).
2. Kiểm tra YAML/schema và quyền, sau đó dùng `diff` để xem tác động.
3. `apply` theo pipeline có kiểm soát.
4. Quan sát rollout, conditions, Events và log; xác nhận tiêu chí hoạt động.
5. Commit và đồng bộ thay đổi phù hợp với hệ thống GitOps nếu được dùng.

Không dùng `apply` như giải pháp “chữa mọi lỗi”. Nếu image không kéo được, Pod Pending hoặc readiness probe lỗi, hãy điều tra nguyên nhân. Gửi lại cùng manifest có thể không cải thiện tình hình.

### Client-side apply và server-side apply

Hai phương pháp đều nhằm áp dụng cấu hình khai báo, nhưng khác cách quản lý trường:

| Kiểu | Ví dụ | Cơ chế quan trọng |
|---|---|---|
| **Client-side apply** (cách dùng `kubectl apply -f` truyền thống) | `kubectl apply -f web.yaml` | Dựa trên cấu hình đã áp dụng lần trước, trạng thái hiện tại và file mới để tạo bản vá ba chiều. Thường dùng annotation `kubectl.kubernetes.io/last-applied-configuration`. |
| **Server-side apply** | `kubectl apply --server-side --field-manager=lab-manager -f web.yaml` | API server theo dõi field ownership bằng `metadata.managedFields`; có thể báo conflict khi một field do manager khác quản lý đã bị đổi. |

Ví dụ lệnh server-side apply dành cho **một workflow quản lý riêng**:

~~~bash
kubectl apply --server-side --field-manager=lab-manager -f web.yaml
~~~

Không tự ý chuyển qua lại giữa hai phương pháp trên resource đang dùng chung mà chưa hiểu cách **chuyển quyền quản lý field**, bởi có thể sinh xung đột hoặc thay đổi ownership. Cờ `--force-conflicts` khi server-side apply có thể chiếm quyền sở hữu field từ manager khác; chỉ dùng khi đã kiểm tra tác động và chủ thể quản lý.

Khi HPA quản lý `spec.replicas` hoặc operator quản lý trường do nó tạo ra, đừng liên tục đặt một giá trị cố định bằng manifest khác. Hai bộ điều khiển có thể giành quyền và khiến số replica dao động.

### Vì sao apply không luôn “khôi phục mọi field”?

Giả sử client-side apply trước đây đã ghi `replicas: 2`, rồi người khác dùng `patch` đặt live `replicas: 3`. File YAML vẫn có `replicas: 2`, và cấu hình áp dụng lần trước cũng là `2`. Theo cơ chế ba chiều, khi trường đó **không đổi trong file** so với cấu hình áp dụng lần trước, chạy lại `kubectl apply -f web.yaml` **không nhất thiết** đưa live về 2. Đây là lý do không được đồng nhất `apply` với thao tác “so sánh toàn bộ YAML và ép trùng mọi giá trị”.

Muốn thực sự thay đổi replica, cần xác định đúng nguồn quản lý rồi cập nhật nó hoặc gửi thao tác có chủ đích, kiểm tra tác nhân có thể tiếp tục thay đổi trường sau đó.

## 6. `kubectl patch`: sửa chính xác một phần đối tượng

`patch` phù hợp cho thao tác nhỏ và rõ ràng: thay số replica tạm thời trong lab, cập nhật annotation hoặc thay một giá trị cấu hình. Nó gửi bản vá tới đối tượng đang tồn tại, **không cập nhật file YAML trong Git**.

### 6.1. JSON Merge Patch: thay các trường dạng object

Ví dụ sau thay `spec.replicas` từ 2 thành 3:

~~~bash
# Ví dụ giả định thực thi trong Bash/zsh trên máy lab
kubectl -n kubectl-ops-lab patch deployment web \
  --type=merge \
  -p '{"spec":{"replicas":3}}'

kubectl -n kubectl-ops-lab get deployment web -o yaml
~~~

JSON Merge Patch hữu ích với trường object đơn giản, nhưng **mảng thường được thay cả mảng** chứ không merge theo tên phần tử. Vì vậy, không dùng tùy tiện kiểu merge này để cập nhật riêng một container trong danh sách `containers` của Pod template.

### 6.2. Strategic Merge Patch: hiểu khóa merge của tài nguyên gốc

Ví dụ cập nhật resource request của container `nginx` trong Deployment:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=strategic \
  -p '{"spec":{"template":{"spec":{"containers":[{"name":"nginx","resources":{"requests":{"cpu":"150m","memory":"64Mi"}}}]}}}}'
~~~

Đối với các loại tài nguyên Kubernetes tích hợp có schema phù hợp, strategic merge có thể ghép phần tử trong danh sách như `containers` dựa trên khóa `name`. Nó không mặc định hỗ trợ CustomResourceDefinition (CRD); kiểu patch khả dụng và hành vi merge phụ thuộc loại resource và schema.

Thay đổi `spec.template` có thể khiến Deployment tạo ReplicaSet mới và rollout Pod; hãy quan sát `rollout status` sau lệnh.

### 6.3. JSON Patch: thao tác theo đường dẫn

JSON Patch biểu diễn một danh sách thao tác `add`, `remove`, `replace`, `move`, `copy`, `test` trên đường dẫn JSON Pointer:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=json \
  -p='[{"op":"replace","path":"/spec/replicas","value":4}]'
~~~

Có thể kết hợp `test` để chỉ sửa khi giá trị hiện tại đúng điều kiện mình dự kiến:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=json \
  -p='[
    {"op":"test","path":"/spec/replicas","value":4},
    {"op":"replace","path":"/spec/replicas","value":2}
  ]'
~~~

Nếu `test` thất bại, toàn bộ request patch sẽ bị từ chối, giúp tránh ghi đè một trạng thái không như dự kiến. Đây không thay thế thiết kế đồng bộ trường và quyền của các controller khác.

Các mẫu quoting trên dành cho **Bash/zsh**. PowerShell/CMD có cách xử lý dấu nháy và JSON khác; trên Windows có thể ưu tiên file patch và tùy chọn `--patch-file` (nếu phiên bản kubectl hỗ trợ) để tránh lỗi escape. Không sao chép nguyên lệnh chứa nháy đơn từ Bash vào một shell khác rồi giả định cú pháp tương đương.

### Patch có nguy cơ nào?

- Patch live là thay đổi ngoài manifest nguồn quản lý; nếu GitOps đồng bộ lại, thay đổi có thể bị ghi đè.
- Các controller, HPA, operator và người khác có thể sửa cùng field; cần kiểm tra ai đang quản lý.
- `patch` trên Pod/Deployment có thể kích hoạt rollout, ảnh hưởng request/limit, môi trường chạy hoặc truy cập mạng.
- Quyền `patch` trong RBAC tách biệt với `update`; trường hợp `kubectl edit` cần quyền sửa phù hợp.
- Các patch thay field không tồn tại hoặc sai cấu trúc có thể lỗi schema, hoặc có kết quả khác trực giác khi gặp mảng/map.

Sau khi patch, kiểm tra **cả `spec` và `status`**; một request ghi thành công không chứng minh workload đã vận hành theo giá trị mới.

## 7. `kubectl edit`: sửa tương tác một đối tượng live

Khi cần nhìn toàn bộ cấu hình hiện tại và thực hiện một chỉnh sửa nhỏ trong môi trường được phép:

~~~bash
kubectl -n kubectl-ops-lab edit deployment web
~~~

`kubectl` lấy đối tượng live, mở trong editor được cấu hình bằng `KUBE_EDITOR` hoặc `EDITOR`, rồi gửi bản thay đổi sau khi bạn lưu/thoát. Trên cluster dùng chung, một tác nhân khác có thể sửa đối tượng trong lúc editor đang mở; API có thể từ chối cập nhật do conflict, và người vận hành phải kiểm tra trạng thái mới trước khi thử lại.

**Bài lab:** thêm annotation ở metadata cấp Deployment:

~~~yaml
metadata:
  annotations:
    training.example/edited-by: kubectl-lab
~~~

Thay đổi annotation ở **`metadata.annotations` của chính Deployment** không giống thay `spec.template.metadata.annotations`: cập nhật Pod template thường kích hoạt rollout Pod mới, còn annotation ở metadata top-level không nhất thiết tạo ReplicaSet mới.

Các nguyên tắc khi dùng `edit`:

1. Chỉ sửa những field có chủ đích; không thay tên, UID, resourceVersion hoặc status.
2. Lưu và quan sát kết quả `kubectl get deployment web -o yaml`.
3. Nếu resource do GitOps quản lý, phản ánh thay đổi có chủ đích vào nguồn cấu hình thay vì giữ drift ngoài Git.
4. Nếu thấy conflict hoặc lỗi validation, đọc thông báo và lấy lại đối tượng mới nhất; không cố gắng ép ghi mà chưa hiểu nguyên nhân.

`kubectl edit` phù hợp với khắc phục sự cố có kiểm soát; đối với thay đổi thường xuyên và có yêu cầu audit/review, file manifest và quy trình apply vẫn dễ tái lập hơn.

## 8. `kubectl delete`: gỡ tài nguyên có kiểm soát

Khác với bốn lệnh trước, `delete` hướng tới **xóa đối tượng khỏi API**. Controller và garbage collector có thể tiếp tục thực hiện các hành động sau khi API chấp nhận yêu cầu xóa. Xóa Deployment thường dẫn tới việc xóa ReplicaSet và Pod thuộc quyền sở hữu theo cascading deletion; xóa Service làm mất địa chỉ truy cập qua Service đó; xóa PVC còn phụ thuộc chính sách thu hồi volume và hệ thống storage.

### Xóa đối tượng cụ thể

~~~bash
# Chỉ xóa Deployment tên web trong namespace lab
kubectl -n kubectl-ops-lab delete deployment web

# Hoặc xóa các đối tượng được định nghĩa trong file web.yaml
kubectl delete -f web.yaml
~~~

Đây là **hai lựa chọn thay thế**, không cần chạy cả hai để dọn cùng một Deployment. Lệnh đầu chỉ xóa Deployment, nên Service `web` vẫn tồn tại; lệnh thứ hai yêu cầu xóa cả Deployment và Service được liệt kê trong manifest. Nếu dùng lựa chọn đầu, cần xóa Service riêng khi kết thúc lab.

Kiểm tra đối tượng đích **trước** khi xóa:

~~~bash
kubectl -n kubectl-ops-lab get deployment web -o wide
kubectl -n kubectl-ops-lab get service web -o wide
kubectl -n kubectl-ops-lab get pods -l app=web
~~~

Khi thao tác qua file, `kubectl delete -f web.yaml` xóa các đối tượng **được liệt kê trong file tại thời điểm chạy**, không mặc định xóa mọi đối tượng từng do file đó tạo ra. Nếu một tài nguyên trước đây đã bị bỏ khỏi file, xóa theo file hiện tại sẽ không tự tìm ra nó. Ngược lại, nếu file đã đổi tên/namespace, hãy kiểm tra chính xác mục tiêu trước khi chạy.

### Xóa không luôn tức thời

- API có thể gắn `deletionTimestamp` khi yêu cầu xóa được chấp nhận; đối tượng còn tồn tại trong thời gian grace period hoặc do finalizer.
- Owner references và propagation policy quyết định việc xóa các đối tượng phụ thuộc. Không mặc định rằng mọi tài nguyên liên quan đều bị xóa ngay.
- Finalizer được dùng để bảo đảm một số bước dọn dẹp hoàn tất trước khi đối tượng biến mất. **Không tự xóa finalizer để “cưỡng bức hết Terminating”** nếu chưa hiểu hệ quả đối với tài nguyên ngoài cluster.
- Không dùng `--force --grace-period=0` theo thói quen. Với Pod, lệnh xóa cưỡng bức có thể loại bỏ đối tượng API trước khi xác nhận tiến trình thật sự đã dừng, gây rủi ro cho workload có trạng thái hoặc mount lưu trữ.

### Cẩn trọng với tài nguyên lưu trữ và namespace

Xóa PVC hoặc namespace có thể dẫn tới mất truy cập hay mất dữ liệu tùy `persistentVolumeReclaimPolicy`, CSI driver, storage backend và cách ứng dụng dùng volume. Một số PersistentVolume được giữ lại với `Retain`; một số có thể bị xóa theo `Delete`. Không có bảo đảm “xóa rồi tạo lại sẽ khôi phục dữ liệu”.

Xóa namespace khiến **toàn bộ tài nguyên namespaced bên trong** đi qua quá trình xóa; do đó chỉ dùng khi namespace dành riêng cho lab và không chứa workload của người khác.

## 9. Bài thực hành tổng hợp: diff → apply → patch → edit → delete

**Chuẩn bị:** chỉ thực hiện trên cluster lab, có `web.yaml` ở mục 3 và namespace `kubectl-ops-lab` do bạn tự tạo. Lệnh ví dụ dùng Bash/zsh. Mỗi bước có mục tiêu kiểm chứng riêng.

### Bước 1 — Đối chiếu context và kiểm tra manifest

~~~bash
kubectl config current-context
kubectl get namespace kubectl-ops-lab
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
~~~

**Quan sát:** trước khi apply lần đầu, diff có thể cho thấy hai resource mới. Không kết luận diff bị lỗi chỉ vì exit code 1.

### Bước 2 — Apply và kiểm tra trạng thái

~~~bash
kubectl apply -f web.yaml
kubectl -n kubectl-ops-lab get deployment web -o wide
kubectl -n kubectl-ops-lab get service web -o wide
kubectl -n kubectl-ops-lab rollout status deployment/web --timeout=180s
kubectl -n kubectl-ops-lab get pods -l app=web
~~~

Hỏi: `spec.replicas` có bằng 2 không? `status.readyReplicas` có bằng 2 không? Nếu chưa, điều kiện/Events nào giải thích sự khác biệt?

### Bước 3 — Patch theo mục tiêu cụ thể

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=merge -p '{"spec":{"replicas":3}}'
kubectl -n kubectl-ops-lab get deployment web -o yaml
kubectl -n kubectl-ops-lab rollout status deployment/web --timeout=180s
~~~

So sánh `spec.replicas` với `status.readyReplicas`. Để đưa replica về 2 bằng thao tác tường minh, có thể dùng lệnh JSON Patch có `test` dưới đây:

~~~bash
kubectl -n kubectl-ops-lab patch deployment web \
  --type=json \
  -p='[{"op":"test","path":"/spec/replicas","value":3},{"op":"replace","path":"/spec/replicas","value":2}]'
~~~

Nếu một tác nhân khác đã thay đổi replicas trong lúc bạn thao tác, `test` sẽ làm request thất bại. Đó là tín hiệu cần kiểm tra lại, không phải lý do ép ghi bằng mọi giá. Nếu trong môi trường lab HPA đã được cấu hình, hãy dừng bài patch replica và kiểm tra ownership trước.

### Bước 4 — Edit để hiểu sửa tương tác

~~~bash
kubectl -n kubectl-ops-lab edit deployment web
kubectl -n kubectl-ops-lab get deployment web -o yaml
~~~

Trong editor, chỉ thêm annotation ở `metadata.annotations` của Deployment như mục 7. Xác minh annotation xuất hiện sau khi lưu. Quan sát xem `spec.template` và Pod rollout có thay đổi không; nếu không thay Pod template thì không kỳ vọng một rollout mới chỉ từ annotation top-level.

### Bước 5 — Delete có phạm vi, dọn tài nguyên lab

~~~bash
kubectl -n kubectl-ops-lab get deployment,service,pods
kubectl delete -f web.yaml
kubectl -n kubectl-ops-lab get deployment,service,pods
~~~

Nếu còn Pod trong quá trình Terminating, quan sát thêm thay vì xóa cưỡng bức. Sau khi xác nhận namespace `kubectl-ops-lab` chỉ do bạn tạo và không chứa đối tượng khác cần giữ:

~~~bash
kubectl delete namespace kubectl-ops-lab
~~~

**Điểm cần ghi lại:** lệnh nào chỉ xem trước? Lệnh nào ghi `spec` nhưng chưa bảo đảm Pod Ready? Lệnh nào chỉ sửa một field? Lệnh nào có thể dẫn đến xóa cả Pod phụ thuộc? Tại sao kiểm tra context/namespace và nguồn quản lý là cần thiết trước từng lệnh ghi?

## 10. Khắc phục sự cố theo từng lệnh

| Dấu hiệu | Nguyên nhân cần nghĩ tới | Kiểm tra/giải quyết |
|---|---|---|
| `kubectl` báo connection refused/timeout | Kubeconfig/context, mạng, API server, proxy | Xem `current-context`, `cluster-info`, đường mạng và chứng thư. |
| `Forbidden` khi apply/patch/delete | RBAC không cho phép verb/resource/namespace | Dùng `kubectl auth can-i` cho đúng đối tượng và thao tác. |
| `BadRequest`, `Invalid` hoặc unknown field | YAML/schema sai, field bất biến hoặc giá trị không hợp lệ | Kiểm tra API version/kind, schema, thụt lề và trường bị báo lỗi. |
| `diff` exit code 1 | Có khác biệt dự kiến | Đọc diff; chỉ coi exit code lớn hơn 1 là lỗi của diff theo quy ước công cụ. |
| `apply` thành công nhưng Pod Pending | Scheduler không chọn được node, thiếu tài nguyên/volume | `describe pod`, Events, requests/taints/PVC. |
| `apply --server-side` báo conflict | Field đang do manager khác sở hữu và giá trị có xung đột | Xem `managedFields`, thống nhất ownership; hạn chế `--force-conflicts`. |
| `patch` thay nhiều hơn dự kiến | Hiểu sai kiểu patch hoặc merge list | Kiểm tra thay đổi, schema, dùng strategic/JSON patch phù hợp. |
| `edit` báo conflict khi lưu | Resource đã được thay đổi đồng thời | Lấy bản mới nhất, so sánh rồi chỉnh lại có chủ đích. |
| `delete` treo ở Terminating | Grace period, finalizer, volume/controller cleanup | Xem `describe`, metadata finalizers và controller liên quan. |
| Field bị “bật lại” sau vài giây | GitOps, HPA, operator hoặc controller khác tiếp tục reconcile | Kiểm tra nguồn cấu hình, quyền sở hữu và lịch sử cập nhật. |

Lệnh quan sát thường dùng:

~~~bash
kubectl -n kubectl-ops-lab describe deployment web
kubectl -n kubectl-ops-lab get pods -l app=web -o wide
kubectl -n kubectl-ops-lab get events --sort-by=.lastTimestamp
kubectl -n kubectl-ops-lab get deployment web -o yaml
~~~

Nếu nguồn lỗi thuộc ứng dụng, kiểm tra thêm container logs, readiness probe, Service/EndpointSlice, DNS và NetworkPolicy. Những công cụ này giúp kết nối thay đổi `spec` với trạng thái quan sát `status`, thay vì suy đoán chỉ từ thông báo `configured`.

## 11. Những nguyên tắc vận hành an toàn cần nhớ

1. **Biết mình đang ở đâu:** xác định context, namespace, tên resource và quyền trước mỗi thao tác ghi.
2. **Xem trước khi áp dụng:** với manifest, đọc lại YAML, dùng server-side dry-run khi phù hợp và `kubectl diff`.
3. **Chọn lệnh theo phạm vi:** dùng `apply` cho cấu hình khai báo, `patch` cho thay đổi nhỏ có mục đích, `edit` cho chỉnh tương tác được phép, `delete` cho dọn/xóa có kế hoạch.
4. **Đồng bộ nguồn quản lý:** trong hệ GitOps hoặc CI/CD, thay đổi ở Git/nguồn cấu hình để tránh bị reconcile ghi đè và để có review/audit.
5. **Tôn trọng field ownership:** không giành quyền quản lý field của HPA, operator hay bộ điều khiển khác khi chưa hiểu tác động.
6. **Phân biệt chấp nhận với sẵn sàng:** API ghi thay đổi thành công không đồng nghĩa Deployment, Service, volume hay ứng dụng đã hoạt động đúng.
7. **Chú ý những hành động khó đảo ngược:** xóa namespace/PVC hoặc ép xóa Pod có thể gây gián đoạn, mất dữ liệu hay mất khả năng quan sát chính xác.

### Tự kiểm tra

1. Bạn cần xem trước tác động của một bản YAML chuẩn bị đưa vào pipeline. Bạn chọn lệnh nào, và cần diễn giải exit code 1 như thế nào?
2. Deployment có `spec.replicas: 3` sau apply nhưng `status.readyReplicas: 1`. `apply` đã thành công chưa, và còn cần kiểm tra điều gì?
3. Bạn cần chỉnh một annotation của một Deployment đang dùng chung. Khi nào nên sửa manifest ở Git, khi nào `patch` hoặc `edit` có thể chấp nhận được?
4. Vì sao JSON Merge Patch có thể gây bất ngờ khi sửa danh sách `containers`? Kiểu patch nào giúp nhắm tới một phần tử theo cấu trúc phù hợp?
5. Hai tác nhân liên tục ghi giá trị khác nhau vào `spec.replicas`. Vì sao gửi lại `kubectl apply -f` không nhất thiết giải quyết tận gốc vấn đề?
6. Bạn định xóa Deployment nhưng muốn giữ Service. Lệnh xóa theo tên và xóa theo `web.yaml` khác nhau thế nào?
7. Khi đối tượng bị kẹt ở Terminating, vì sao không nên xóa finalizer hoặc dùng `--force --grace-period=0` ngay?
8. Những thông tin nào trong kubeconfig tuyệt đối không nên sao chép vào log/tài liệu công khai?

**Ghi nhớ:** `diff` giúp dự đoán thay đổi, `apply` áp dụng khai báo, `patch` thay một phần, `edit` chỉnh trực tiếp, còn `delete` yêu cầu loại bỏ tài nguyên. Sử dụng chúng theo đúng mục đích, luôn kiểm tra context, ownership và trạng thái sau thao tác sẽ giúp bạn triển khai, cập nhật và khắc phục sự cố Kubernetes có kiểm soát.
