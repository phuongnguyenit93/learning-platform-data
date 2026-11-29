# Lọc dữ liệu bằng label selector, field selector, JSONPath hoặc định dạng tùy chỉnh

Khi một cluster Kubernetes chỉ có vài Pod, lệnh `kubectl get pods` thường đủ để quan sát hệ thống. Nhưng ở môi trường có nhiều namespace, hàng trăm Deployment, Service và hàng nghìn Pod, việc đọc toàn bộ danh sách rồi tìm thủ công vừa chậm vừa dễ bỏ sót. `kubectl` cung cấp các cơ chế **chọn đối tượng** và **định dạng kết quả** để trả lời những câu hỏi như: “Pod của ứng dụng nào đang chạy trên node này?”, “Deployment nào thuộc môi trường staging?”, “Pod nào chưa vào phase Running?”, hay “Làm sao xuất tên, node và trạng thái của từng Pod thành bảng để kiểm tra?”.

Bài học thuộc chương **kubectl và kubeconfig**, trong phạm vi vận hành Kubernetes theo trạng thái mong muốn: triển khai, cập nhật, giám sát và khắc phục sự cố các workload như Pod, Deployment, Service và những tài nguyên liên quan đến networking, lưu trữ, scheduling, RBAC và autoscaling.

Sau khi hoàn thành, bạn có thể:

- Phân biệt **label selector**, **field selector** với phép trích xuất **JSONPath** và định dạng **custom-columns**.
- Viết truy vấn `kubectl get` có lựa chọn namespace/context rõ ràng và giới hạn kết quả ngay tại API server khi có thể.
- Dùng điều kiện bằng, khác, thuộc tập hợp, tồn tại hoặc không tồn tại nhãn; sử dụng field selector cho các trường được từng loại tài nguyên hỗ trợ.
- Trích xuất trường lồng nhau, danh sách và điều kiện bằng JSONPath; tạo bảng có cột riêng bằng `custom-columns`.
- Kết hợp bộ lọc và đầu ra để giám sát rollout, xác định Pod trên một node và khoanh vùng sự cố workload.
- Nhận biết lỗi thường gặp về quoting shell, trường thiếu, điều kiện phase/Ready, quyền RBAC và phạm vi namespace.

## 1. Mô hình tư duy: chọn đối tượng trước, hiển thị sau

Một lệnh `kubectl get` có thể chia thành các giai đoạn:

~~~mermaid
flowchart LR
    C["Context + namespace + quyền RBAC"] --> API["Kubernetes API server"]
    L["Label selector (-l)"] --> API
    F["Field selector (--field-selector)"] --> API
    API --> R["Danh sách đối tượng phù hợp"]
    R --> P["Định dạng phía kubectl: -o, JSONPath, custom-columns"]
    P --> T["Đầu ra tên / bảng / JSON / YAML"]
~~~

| Công cụ | Mục đích chính | Hoạt động ở đâu? | Ví dụ câu hỏi |
| --- | --- | --- | --- |
| **Label selector**: `-l` hoặc `--selector` | Chọn đối tượng theo `metadata.labels` | API server | Pod nào có `app=checkout` và `env=prod`? |
| **Field selector**: `--field-selector` | Chọn đối tượng theo **một số trường được API hỗ trợ** | API server | Pod nào có `spec.nodeName=worker-1`? |
| **JSONPath**: `-o jsonpath=...` | Lấy giá trị từ cấu trúc JSON, có thể duyệt danh sách/lọc kết quả cục bộ | `kubectl` sau khi nhận dữ liệu | In tên và phase từng Pod |
| **Custom columns**: `-o custom-columns=...` | Hiển thị bảng với các cột tự chọn | `kubectl` sau khi nhận dữ liệu | Hiển thị Pod, node, phase, labels |
| **Các đầu ra khác**: `-o wide/json/yaml/name`, `--show-labels`, `-L` | Thay đổi mức chi tiết/kiểu hiển thị | `kubectl` | Xem Pod IP, bản ghi YAML hoặc tên tài nguyên |

**Điểm mấu chốt:** `-l` và `--field-selector` giảm số đối tượng được trả về ngay từ yêu cầu API khi loại tài nguyên hỗ trợ; `JSONPath` và `custom-columns` chủ yếu quyết định **cách xử lý và hiển thị các đối tượng đã nhận**. Dùng JSONPath để in ít dòng không có nghĩa API server đã gửi ít đối tượng.

## 2. Xác định đúng cluster, namespace và quyền trước khi lọc

`kubectl` dùng **kubeconfig** để chọn context (cluster + thông tin xác thực + namespace mặc định, nếu có). Một truy vấn lọc đúng cú pháp nhưng chạy sai context có thể trả dữ liệu của cluster khác; một lệnh không ghi `-n` có thể chỉ tìm namespace mặc định của context hiện tại.

Các lệnh đọc thông tin an toàn:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl get namespaces
~~~

Phạm vi truy vấn:

~~~bash
# Chỉ namespace cụ thể
kubectl -n production get pods

# Các namespace mà tài khoản có quyền liệt kê
kubectl get pods -A

# Chỉ rõ context mà không sửa context mặc định của kubeconfig
kubectl --context=<CONTEXT_NAME> -n production get deployments
~~~

`-A` tương đương `--all-namespaces` đối với những tài nguyên thuộc namespace. Với tài nguyên cấp cluster như Node, không cần namespace. Khi thiếu quyền liệt kê, API có thể trả lỗi `Forbidden`; điều đó **không chứng minh tài nguyên không tồn tại**.

Xác minh quyền:

~~~bash
kubectl auth can-i list pods -n production
kubectl auth can-i list deployments --all-namespaces
kubectl auth can-i get pods -n production
~~~

`get` một đối tượng theo tên và `list` một tập đối tượng là hai quyền RBAC khác nhau. Để dùng `kubectl get pods -l ...`, tài khoản thường cần quyền **list** tương ứng. Label selector không thay thế cơ chế phân quyền và không vượt qua RBAC.

Trong các ví dụ bên dưới, thay `production`, `<CONTEXT_NAME>`, `<NODE_NAME>` và những chỗ đặt trong dấu `<...>` bằng giá trị thực tế. Không chạy lệnh kiểm tra trên production khi chưa xác nhận context đích.

## 3. Label selector: chọn tài nguyên theo metadata.labels

**Label** là cặp khóa–giá trị gắn vào `metadata.labels`, dùng để phân loại và chọn đối tượng. Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
  namespace: production
  labels:
    app: checkout
    environment: production
    tier: backend
    app.kubernetes.io/part-of: shop
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
~~~

Một label selector có thể chọn Pod này theo ứng dụng, môi trường, tầng chức năng hoặc các nhãn khác. Labels là metadata do người dùng hoặc controller quản lý; **không phải bằng chứng Pod đang Ready** và **không tự tạo quan hệ owner–dependent**.

### 3.1. Điều kiện bằng và khác

~~~bash
# app bằng checkout
kubectl -n production get pods -l app=checkout

# Cú pháp == tương đương =
kubectl -n production get pods -l 'app==checkout'

# environment khác production
kubectl -n production get pods -l 'environment!=production'

# Nhiều điều kiện nối bằng dấu phẩy: logic AND
kubectl -n production get pods -l 'app=checkout,environment=production'
~~~

Điểm thường bị bỏ qua: `environment!=production` **có thể chọn cả đối tượng không có label `environment`**. Nếu ý định là “có nhãn environment nhưng giá trị khác production”, cần thêm điều kiện tồn tại:

~~~bash
kubectl -n production get pods -l 'environment,environment!=production'
~~~

### 3.2. Điều kiện thuộc tập hợp

~~~bash
# Chọn production hoặc staging
kubectl get pods -A -l 'environment in (production,staging)'

# Loại các nhãn môi trường này; có thể gồm object không có label environment
kubectl get pods -A -l 'environment notin (development,testing)'

# Kết hợp điều kiện theo kiểu AND
kubectl -n production get deployments -l 'app=checkout,tier in (api,worker)'
~~~

Các cú pháp `in` và `notin` hữu ích khi một đối tượng có thể thuộc nhiều môi trường hoặc nhóm chức năng. Trong cùng một selector, dấu phẩy kết hợp các điều kiện theo **AND**, không phải OR tổng quát giữa các khóa. Nếu muốn điều kiện OR phức tạp như “`app=checkout` **hoặc** `team=payments`”, hãy cân nhắc chạy hai truy vấn hoặc chuẩn hóa một nhãn nhóm; đừng giả định bộ chọn label hỗ trợ biểu thức boolean tùy ý.

### 3.3. Chọn label tồn tại hoặc vắng mặt

~~~bash
# Có key environment, bất kể giá trị
kubectl -n production get pods -l environment

# Không có key debug
kubectl -n production get pods -l '!debug'

# Có app nhưng không có maintenance
kubectl -n production get pods -l 'app,!maintenance'
~~~

**Vắng mặt khác giá trị rỗng:** một label `debug: ""` vẫn có key `debug`. Điều kiện `!debug` chỉ khớp đối tượng **không có key** đó.

### 3.4. Xem label và cột label riêng

~~~bash
kubectl -n production get pods --show-labels
kubectl -n production get pods -L app -L environment
kubectl -n production get deployments -l app=checkout --show-labels
~~~

`--show-labels` thường hiển thị danh sách label dưới một cột; `-L` (viết đầy đủ `--label-columns`) hiển thị từng khóa label thành cột riêng. Trường không có label tương ứng được hiển thị bằng dấu thay thế, thường là `<none>`, tùy định dạng.

### 3.5. Quy tắc thiết kế label để lọc ổn định

Một bộ label nhất quán nên giúp người vận hành trả lời ít nhất: **ứng dụng nào, thành phần nào, môi trường nào, nhóm nào quản lý**. Kubernetes khuyến nghị các nhãn chung như:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/instance: checkout-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: storefront
    app.kubernetes.io/managed-by: helm
~~~

Không giả định mọi dự án đều có đầy đủ các nhãn này: cần xem manifest/Helm chart thực tế. Một số thành phần như Service, ReplicaSet và NetworkPolicy cũng dùng selectors; **đổi label hoặc selector tùy tiện có thể làm Service mất endpoint, controller không nhận diện đúng Pod hoặc làm NetworkPolicy tác động sai phạm vi**.

Trong Kubernetes, selector của nhiều controller có ràng buộc bất biến sau khi tạo, ví dụ `Deployment.spec.selector` trong các phiên bản apps/v1; hãy chuẩn hóa label từ đầu.

## 4. Field selector: lọc theo trường được API hỗ trợ

**Field selector** lọc đối tượng theo giá trị của một số trường nhất định trong API. Khác với labels, tập trường hỗ trợ không tùy ý và có thể khác nhau giữa các loại tài nguyên.

Ví dụ thực tế với Pod:

~~~bash
# Chỉ Pod có phase Running
kubectl -n production get pods --field-selector=status.phase=Running

# Pod chưa thuộc phase Running
kubectl -n production get pods --field-selector='status.phase!=Running'

# Pod được gán vào một node cụ thể
kubectl get pods -A --field-selector='spec.nodeName=<NODE_NAME>'

# Chọn đúng tên một Pod bằng field selector
kubectl -n production get pods --field-selector='metadata.name=checkout-api-xyz'
~~~

Các trường phổ biến được Kubernetes hỗ trợ với Pod gồm `metadata.name`, `metadata.namespace`, `spec.nodeName` và `status.phase`. Có nhiều trường hỗ trợ khác tùy Kind, chẳng hạn các trường của Event hoặc Secret; nên tham khảo tài liệu/API của Kind cụ thể, không suy từ khả năng truy cập JSON.

### 4.1. Các toán tử của field selector

Các toán tử thường dùng là `=`, `==` và `!=`:

~~~bash
kubectl -n production get pods --field-selector='status.phase=Pending'
kubectl -n production get pods --field-selector='status.phase!=Succeeded'
kubectl -n production get pods --field-selector='metadata.namespace=production,status.phase=Running'
~~~

Dấu phẩy kết hợp điều kiện theo **AND**. Field selector **không có cú pháp `in`, `notin` hoặc điều kiện tồn tại giống label selector**. Cần nhớ: `metadata.namespace` chỉ có ý nghĩa phù hợp với loại đối tượng và phạm vi truy vấn; ví dụ thứ ba chủ yếu minh họa cú pháp, trong khi `-n production` đã giới hạn namespace.

Truy vấn trường không được hỗ trợ có thể thất bại:

~~~bash
# Ví dụ KHÔNG hợp lệ với Pod: API không hỗ trợ field selector này
kubectl get pods --field-selector='spec.containers[0].image=nginx'
~~~

API server thường trả lỗi `BadRequest` với thông báo field label không hỗ trợ. Muốn trích xuất image, hãy dùng `-o custom-columns` hoặc JSONPath; muốn **lọc theo image** ở quy mô lớn, cân nhắc chuẩn hóa label, dùng công cụ kiểm kê phù hợp hoặc lọc dữ liệu JSON ở phía client sau khi truy vấn có phạm vi nhỏ.

### 4.2. `status.phase` không đồng nghĩa Ready

Các phase phổ biến của Pod là `Pending`, `Running`, `Succeeded`, `Failed` và `Unknown`. `CrashLoopBackOff`, `ImagePullBackOff` hay `ContainerCreating` thường là thông tin reason/trạng thái container được `kubectl` hiển thị, **không phải giá trị của `Pod.status.phase`**.

Do đó:

~~~bash
kubectl -n production get pods --field-selector='status.phase=Running'
~~~

không đảm bảo mọi Pod được chọn đều **Ready** hoặc phục vụ được traffic. Phải đọc thêm `status.conditions`, `containerStatuses`, readiness probe và các trường status/condition của Deployment khi chẩn đoán.

### 4.3. So sánh label và field selector

| Tiêu chí | Label selector | Field selector |
| --- | --- | --- |
| Nguồn dữ liệu | `metadata.labels` | Một số trường API được hỗ trợ |
| Cách tổ chức giá trị | Nhóm do người dùng/controller gắn | Thông tin đối tượng/API, ví dụ node hoặc phase |
| Toán tử | Bằng, khác, `in`, `notin`, tồn tại, không tồn tại | Bằng, khác |
| Mức linh hoạt | Có thể thiết kế khóa label mới | Chỉ dùng trường được server hỗ trợ |
| Ví dụ | Tìm tất cả Pod của `app=checkout` | Tìm tất cả Pod được gán vào `worker-1` |
| Điểm cần tránh | Nhãn thiếu/sai dễ tạo kết quả không mong muốn | Đọc được trường qua JSON không có nghĩa lọc được bằng field selector |

## 5. Kết hợp label và field selector trên cùng truy vấn

Hai loại selector có thể được sử dụng cùng lúc. API trả các đối tượng thỏa mãn **đồng thời** phạm vi namespace, điều kiện label và điều kiện field:

~~~bash
# Pod của checkout trong production đã ở phase Running
kubectl -n production get pods \
  -l 'app=checkout,environment=production' \
  --field-selector='status.phase=Running'

# Pod của checkout đang chạy trên một node cụ thể
kubectl -n production get pods \
  -l app=checkout \
  --field-selector='spec.nodeName=<NODE_NAME>' \
  -o wide

# Pod đang Pending thuộc những môi trường có nhãn environment
kubectl get pods -A \
  -l environment \
  --field-selector='status.phase=Pending'
~~~

Ví dụ dùng dấu `\` để xuống dòng theo **Bash/Unix shell**. Trên Windows PowerShell, nên nhập mỗi lệnh trên một dòng, hoặc dùng cú pháp nối dòng tương ứng của PowerShell; đừng sao chép `\` như dấu nối dòng trong PowerShell.

**Phân biệt hai loại lọc:** `app=checkout` là label; `spec.nodeName=<NODE_NAME>` là field. Nếu gõ `-l spec.nodeName=worker-1`, lệnh sẽ tìm **label có key đó**, không truy vấn node assignment thực tế.

## 6. JSONPath: trích xuất trường và duyệt danh sách đối tượng

`-o jsonpath=...` dùng các biểu thức JSONPath mà `kubectl` hỗ trợ để in một hoặc nhiều trường từ đối tượng Kubernetes dưới dạng cấu trúc JSON. Nó đặc biệt hữu ích khi bạn cần lấy **một tập giá trị chính xác** để đọc hoặc đưa vào script.

### 6.1. Những cú pháp quan trọng

| Biểu thức | Ý nghĩa |
| --- | --- |
| `{.metadata.name}` | Tên của **một đối tượng** |
| `{.items[*].metadata.name}` | Tên của mọi phần tử trong List |
| `{range .items[*]}...{end}` | Duyệt từng phần tử để định dạng theo dòng |
| `{.spec.nodeName}` | Node được gán cho một Pod |
| `{.status.phase}` | Phase của một Pod |
| `{"\n"}`, `{"\t"}` | In ký tự xuống dòng/tab |
| `{.metadata.labels.app}` | Giá trị của label `app` |
| `{.metadata.labels.app\.kubernetes\.io/name}` | Đọc label có ký tự `.` trong khóa |

Ví dụ một đối tượng đã biết tên:

~~~bash
kubectl -n production get pod <POD_NAME> \
  -o jsonpath='{.metadata.name}'
~~~

Kết quả có thể **không tự xuống dòng**. Với danh sách nhiều Pod, dùng `range`:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'
~~~

In tên, node và phase:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}{end}'
~~~

Trường `spec.nodeName` có thể chưa có khi Pod chưa được scheduler gán node, dẫn đến cột rỗng. Nếu cần bảng dễ đọc với placeholder, `custom-columns` thường thuận tiện hơn.

### 6.2. Truy xuất mảng và trường lồng nhau

Lấy tên container khai báo trong Pod:

~~~bash
kubectl -n production get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].name}'
~~~

Lấy image của container:

~~~bash
kubectl -n production get pod <POD_NAME> \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}'
~~~

Nếu Pod có container khởi tạo (`initContainers`), sidecar khai báo theo cơ chế init container hoặc container tạm thời (`ephemeralContainers`), `.spec.containers` **không chứa toàn bộ** các nhóm đó. Cần kiểm tra đúng đường dẫn trong PodSpec theo điều kiện vận hành.

### 6.3. Dùng bộ lọc JSONPath trên kết quả đã nhận

Ví dụ lọc phần tử Pod theo phase trong **danh sách đã lấy về**:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[?(@.status.phase=="Running")]}{.metadata.name}{"\n"}{end}'
~~~

Biểu thức dạng `?(@....)` chọn phần tử trong mảng khi phù hợp điều kiện JSONPath được `kubectl` hỗ trợ. Nhưng với trường `status.phase`, **nên ưu tiên field selector** vì API server hỗ trợ lọc trực tiếp:

~~~bash
kubectl -n production get pods \
  --field-selector='status.phase=Running' \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'
~~~

Không coi JSONPath của `kubectl` là một triển khai đầy đủ của mọi biến thể JSONPath trên Internet. Cụ thể, **regex không được hỗ trợ trong bộ lọc JSONPath của kubectl**; khi cần tìm mẫu phức tạp hoặc xử lý dữ liệu sâu, có thể dùng `-o json` kết hợp công cụ như `jq` trên máy quản trị.

### 6.4. Khóa label có dấu chấm và dấu gạch chéo

Kubernetes khuyến nghị label theo dạng `app.kubernetes.io/name`. Dấu chấm trong JSONPath dạng dot-notation có nghĩa đặc biệt, nên cần escape:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.labels.app\.kubernetes\.io/name}{"\n"}{end}'
~~~

Vì tên label có ký tự đặc biệt, cách trích xuất dễ sai nếu thiếu `\` trước dấu chấm. Kiểm tra bằng `-o json` để xác nhận cấu trúc khóa thực tế khi cần.

### 6.5. Quoting trong Bash và PowerShell

Các ví dụ dùng cặp dấu nháy đơn bên ngoài biểu thức JSONPath để Bash giữ nguyên `{...}`, dấu ngoặc kép bên trong và ký tự `\`. Với **Windows PowerShell**, đặc biệt Windows PowerShell 5.1 khi chuyển tham số có dấu nháy kép cho chương trình native, cách truyền chuỗi có thể khác. Khi gặp lỗi template bất thường:

- Thử câu lệnh đơn giản với `{.metadata.name}` trước.
- Chuyển sang một dòng và kiểm tra **giá trị tham số thực sự** nhận được.
- Nếu template phức tạp, lưu biểu thức JSONPath vào một file riêng trên **máy thao tác** rồi dùng `-o jsonpath-file=<PATH>`, tránh nhiều tầng quoting.
- Với các phép xử lý quan trọng, có thể xuất `-o json` và dùng parser JSON thích hợp thay vì dựa vào chuỗi bảng.

Đừng tự thay dấu nháy hoặc dấu escape hàng loạt khi chưa xác định shell đang sử dụng.

## 7. custom-columns: tạo bảng dễ đọc với các trường mình chọn

Khi muốn bảng có header, nhiều cột cố định và dấu thay thế cho giá trị thiếu, `-o custom-columns` là một lựa chọn tiện lợi.

~~~bash
kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase'
~~~

Ví dụ về dạng kết quả (chỉ minh họa):

~~~text
NAME                        NODE       PHASE
checkout-7dfc9-abc12        worker-1   Running
checkout-7dfc9-def34        worker-2   Running
checkout-7dfc9-ghi56        <none>     Pending
~~~

Các biểu thức sau dấu `:` là đường dẫn tới trường của từng object; chúng không phải field selectors mà server dùng để chọn object.

### 7.1. Thêm label hoặc thông tin container

~~~bash
kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,APP:.metadata.labels.app,ENV:.metadata.labels.environment,NODE:.spec.nodeName,PHASE:.status.phase'

kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,IMAGES:.spec.containers[*].image,READY:.status.containerStatuses[*].ready'
~~~

Trong cột `READY`, nếu Pod có nhiều container, kết quả có thể là một **danh sách giá trị boolean**, không phải điều kiện Ready tổng thể của Pod. Nếu cần xác định Pod Ready, hãy đọc `status.conditions` và lệnh `kubectl get pods`/`describe` phù hợp.

### 7.2. Sắp xếp, ẩn header và các định dạng dựng sẵn

~~~bash
# Sắp xếp theo thời điểm tạo
kubectl -n production get pods \
  --sort-by=.metadata.creationTimestamp \
  -o custom-columns='NAME:.metadata.name,CREATED:.metadata.creationTimestamp,PHASE:.status.phase'

# Chỉ lấy tên dạng resource/name
kubectl -n production get pods -o name

# Xem thêm thông tin có sẵn từ máy chủ, như Pod IP và node
kubectl -n production get pods -o wide

# Không in header bảng
kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName' \
  --no-headers
~~~

`--sort-by` sử dụng đường dẫn dạng JSONPath để sắp xếp các đối tượng được lấy về; nó **không phải selector server-side**. Với tập dữ liệu quá lớn, nên thu hẹp bằng namespace/label/field trước, rồi mới sắp xếp/định dạng.

### 7.3. Dùng file định nghĩa cột khi truy vấn dài

Trên máy quản trị, tạo file `pod-columns.txt` với **một dòng ánh xạ** từ tiêu đề cột sang đường dẫn trường:

~~~text
NAME:.metadata.name,NAMESPACE:.metadata.namespace,NODE:.spec.nodeName,PHASE:.status.phase
~~~

Sau đó dùng:

~~~bash
kubectl get pods -A -o custom-columns-file=pod-columns.txt
~~~

**Chú ý:** Nội dung `custom-columns-file` dùng các cặp `HEADER:JSONPath` phân tách bằng dấu phẩy, giống biểu thức `custom-columns` trực tiếp. Cách này giảm lỗi quoting trên shell khi lệnh dài.

## 8. Bài thực hành: lọc trên các workload được gắn label nhất quán

### 8.1. Điều kiện và cách tổ chức lab

Bài lab cần cluster thử nghiệm, `kubectl` có quyền tạo namespace, Deployment và Service. Chỉ tạo tài nguyên trong namespace **`selector-lab`**. Bạn sẽ có:

- Một Deployment frontend `web-prod` với label `app=web`, `environment=production`.
- Một Deployment frontend `web-staging` với label `app=web`, `environment=staging`.
- Một Deployment backend `worker-prod` với label `app=worker`, `environment=production`.
- Một Service `web-prod` chỉ chọn Pod frontend **production**, tránh trộn traffic staging.

Tạo namespace:

~~~bash
kubectl create namespace selector-lab
~~~

Lưu manifest bên dưới thành `selector-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-prod
  namespace: selector-lab
  labels:
    app: web
    environment: production
    tier: frontend
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
      environment: production
      tier: frontend
  template:
    metadata:
      labels:
        app: web
        environment: production
        tier: frontend
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-staging
  namespace: selector-lab
  labels:
    app: web
    environment: staging
    tier: frontend
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
      environment: staging
      tier: frontend
  template:
    metadata:
      labels:
        app: web
        environment: staging
        tier: frontend
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: worker-prod
  namespace: selector-lab
  labels:
    app: worker
    environment: production
    tier: backend
spec:
  replicas: 1
  selector:
    matchLabels:
      app: worker
      environment: production
      tier: backend
  template:
    metadata:
      labels:
        app: worker
        environment: production
        tier: backend
    spec:
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c", "while true; do sleep 600; done"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-prod
  namespace: selector-lab
  labels:
    app: web
    environment: production
spec:
  selector:
    app: web
    environment: production
    tier: frontend
  ports:
    - port: 80
      targetPort: 80
~~~

Lưu ý phân biệt: labels ở `Deployment.metadata.labels` giúp **lọc Deployment**; labels ở `spec.template.metadata.labels` được gắn lên Pod được tạo; còn `spec.selector.matchLabels` giúp Deployment/ReplicaSet xác định Pod do mình quản lý. Service chọn Pod qua `spec.selector`. Vì vậy trong lab, chúng ta cố ý gắn labels nhất quán trên các cấp.

Triển khai và chờ ứng dụng:

~~~bash
kubectl apply -f selector-lab.yaml
kubectl -n selector-lab rollout status deployment/web-prod
kubectl -n selector-lab rollout status deployment/web-staging
kubectl -n selector-lab rollout status deployment/worker-prod
kubectl -n selector-lab get deployments,pods,services --show-labels
~~~

Nếu quota, node capacity, image pull hoặc CNI gặp lỗi, rollout có thể chưa đạt; khi đó thực hành lọc vẫn dùng được trên tài nguyên đã có, nhưng cần đánh dấu trạng thái Pod chưa hội tụ.

### 8.2. Bài A — Lọc theo label

~~~bash
# Chỉ Pod ứng dụng web
kubectl -n selector-lab get pods -l app=web

# Chỉ Pod production
kubectl -n selector-lab get pods -l environment=production

# Chỉ frontend thuộc một trong hai môi trường
kubectl -n selector-lab get pods -l 'environment in (production,staging),tier=frontend'

# Chỉ workload production ở cấp Deployment
kubectl -n selector-lab get deployments -l environment=production

# In cột label rõ ràng
kubectl -n selector-lab get pods -L app -L environment -L tier
~~~

Theo desired state của lab, khi các Deployment đã tạo đủ Pod:

| Truy vấn | Số Pod kỳ vọng | Vì sao |
| --- | ---: | --- |
| `-l app=web` | 3 | Hai Pod của web-prod, một Pod của web-staging |
| `-l environment=production` | 3 | Hai web-prod và một worker-prod |
| `-l 'environment in (production,staging),tier=frontend'` | 3 | Ba frontend thuộc hai môi trường |
| `-l 'app=worker,environment=production'` | 1 | Một backend worker-prod |

Đây là **số Pod mong muốn**, không phải bảo đảm số Pod hiện tại trong mọi thời điểm. Nếu rollout chưa hoàn tất hoặc controller đang thay Pod, kết quả có thể khác. Đọc `Deployment.status` và events để giải thích.

### 8.3. Bài B — Lọc theo field

~~~bash
# Pod chưa được điều hòa tới phase Running
kubectl -n selector-lab get pods --field-selector='status.phase!=Running'

# Pod đang ở phase Running và thuộc production
kubectl -n selector-lab get pods \
  -l environment=production \
  --field-selector='status.phase=Running'
~~~

Để thử `spec.nodeName`, trước hết liệt kê node thực:

~~~bash
kubectl -n selector-lab get pods -o wide
~~~

Sau đó thay `<NODE_NAME>` bằng một node đang có Pod:

~~~bash
kubectl -n selector-lab get pods \
  --field-selector='spec.nodeName=<NODE_NAME>' \
  -o wide
~~~

Kết quả chỉ gồm Pod trong namespace `selector-lab` được gán vào node đó. Muốn xem mọi namespace có quyền, thay `-n selector-lab` bằng `-A`.

### 8.4. Bài C — JSONPath và bảng tự chọn

Trích xuất danh sách tên Pod:

~~~bash
kubectl -n selector-lab get pods -l app=web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'
~~~

Trích xuất tên, nhãn môi trường và phase:

~~~bash
kubectl -n selector-lab get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.labels.environment}{"\t"}{.status.phase}{"\n"}{end}'
~~~

Đổi sang bảng:

~~~bash
kubectl -n selector-lab get pods \
  -o custom-columns='NAME:.metadata.name,APP:.metadata.labels.app,ENV:.metadata.labels.environment,NODE:.spec.nodeName,PHASE:.status.phase'
~~~

Bạn sẽ thấy một công cụ phục vụ **lọc tập dữ liệu**, một công cụ phục vụ **trích xuất giá trị** và một công cụ phục vụ **hiển thị bảng**. Ba nhu cầu này có thể được kết hợp trong một lệnh.

### 8.5. Bài D — Kiểm tra Service chọn đúng Pod

~~~bash
kubectl -n selector-lab get service web-prod -o yaml
kubectl -n selector-lab get pods -l 'app=web,environment=production,tier=frontend'
kubectl -n selector-lab get endpointslices -l kubernetes.io/service-name=web-prod
~~~

Service selector cần khớp hai Pod của `web-prod` khi chúng đủ điều kiện; Pod staging **không được chọn**. EndpointSlice phản ánh endpoint sau khi các controller quan sát trạng thái thực; không khẳng định Pod đang nhận traffic chỉ bằng việc có label giống selector.

### 8.6. Dọn bài lab

Chỉ khi namespace được tạo **riêng cho bài lab** và không chứa tài nguyên cần giữ:

~~~bash
kubectl delete namespace selector-lab
~~~

Việc xóa namespace sẽ dọn toàn bộ tài nguyên namespaced bên trong. Không sử dụng thao tác này trên namespace chung của nhóm hoặc production.

## 9. Các tình huống thực tế khi giám sát và khắc phục sự cố

### 9.1. Điều tra Pod Pending trên từng node

Muốn xem Pod chưa Running trong toàn cluster:

~~~bash
kubectl get pods -A --field-selector='status.phase!=Running' -o wide
~~~

Kết quả có thể chứa Pod `Succeeded` hoặc `Failed`, vốn không phải tất cả đều lỗi. Muốn điều tra Pod thực sự `Pending`, thu hẹp:

~~~bash
kubectl get pods -A --field-selector='status.phase=Pending' -o wide
~~~

Sau đó `kubectl -n <NAMESPACE> describe pod <POD_NAME>` để xem scheduling events, image pull, volume binding và điều kiện node. Không gán mọi Pod Pending cho scheduler: một Pod có thể đã được gán node nhưng runtime/CNI/CSI chưa hoàn tất.

### 9.2. Liệt kê workload theo ownership/môi trường

~~~bash
# Deployment theo nhãn team do tổ chức quy định
kubectl get deployments -A -l team=payments

# Pod thuộc app trong một namespace, xem thêm thông tin node
kubectl -n production get pods -l app=checkout -o wide

# Service theo nhãn app (nếu chính Service có nhãn này)
kubectl -n production get services -l app=checkout
~~~

**Selector của Service không phải metadata.labels của Service.** `kubectl get services -l app=checkout` chỉ tìm những Service **được gắn** `metadata.labels.app=checkout`; nó không tìm mọi Service có `spec.selector.app=checkout`. Nếu cần phân tích selector của Service, xem `kubectl get service <NAME> -o yaml` hoặc trích xuất `.spec.selector` bằng JSONPath.

### 9.3. Kiểm tra Deployment chưa sẵn sàng

~~~bash
kubectl -n production get deployments \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
~~~

`DESIRED` là replica mong muốn; `READY` và `AVAILABLE` là trạng thái điều hòa. Nếu giá trị status còn thiếu hoặc thấp hơn desired, đọc tiếp `kubectl describe deployment`, ReplicaSet, Pod và events. `custom-columns` chỉ giúp nhìn nhanh các giá trị, **không tự chứng minh nguyên nhân**.

### 9.4. Kiểm tra HPA và tài nguyên theo nhãn

~~~bash
kubectl -n production get hpa
kubectl -n production get hpa \
  -o custom-columns='NAME:.metadata.name,MIN:.spec.minReplicas,MAX:.spec.maxReplicas,TARGET_KIND:.spec.scaleTargetRef.kind,TARGET_NAME:.spec.scaleTargetRef.name'
~~~

HPA có thể cập nhật số replica mong muốn qua Scale API; nếu thấy Deployment replica thay đổi sau `kubectl scale`, cần kiểm tra HPA/controller liên quan. Đây là ví dụ việc quan sát **spec/status** và chọn đúng trường hữu ích hơn chỉ đọc bảng Pod.

### 9.5. Xem tài nguyên theo thời gian tạo

~~~bash
kubectl -n production get pods \
  -l app=checkout \
  --sort-by=.metadata.creationTimestamp \
  -o custom-columns='NAME:.metadata.name,CREATED:.metadata.creationTimestamp,NODE:.spec.nodeName,PHASE:.status.phase'
~~~

Lệnh giúp đối chiếu Pod cũ/mới trong rollout. Nhưng một Pod mới không đồng nghĩa phiên bản ứng dụng đã đúng: cần kiểm tra image, labels, ReplicaSet ownerReferences và trạng thái Deployment.

## 10. Các lỗi thường gặp và cách phân biệt

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `No resources found` | Namespace/context sai, label thiếu/sai, field selector không khớp | Kiểm tra `current-context`, `-n`/`-A`, `--show-labels`, thử bỏ từng điều kiện |
| `Forbidden` | Thiếu RBAC `list`/`get` | `kubectl auth can-i list <resource> -n <ns>`; không tăng quyền tùy tiện |
| Lỗi `field label not supported` | Dùng field selector với trường API không hỗ trợ | Tra field selector theo Kind; dùng JSONPath để hiển thị |
| `-l spec.nodeName=...` không ra Pod | Đang lọc label tên `spec.nodeName` chứ không phải field | Dùng `--field-selector='spec.nodeName=...'` |
| JSONPath không in gì | Sai đường dẫn; object không có field; dùng `.items` trên object đơn; quoting lỗi | Xem `-o json`; thử biểu thức đơn; phân biệt object/List |
| JSONPath mất xuống dòng | Template chỉ in giá trị liên tiếp | Dùng `range` kèm `{"\n"}` |
| Label có dấu chấm không hiển thị | Thiếu escape `\.` trong JSONPath | Xem `metadata.labels`; escape dấu chấm |
| Cột `READY` là nhiều `true/false` | Đang in `containerStatuses[*].ready` của các container | Kiểm tra Pod conditions hoặc `kubectl get pods` |
| Pod ở phase Running nhưng ứng dụng lỗi | Running không đồng nghĩa container Ready hoặc HTTP thành công | `kubectl describe pod`, logs, readiness probe |
| Service không có endpoint dù Pod có label | Pod chưa Ready, Service selector khác, networking/EndpointSlice chưa cập nhật | Đối chiếu `spec.selector`, labels Pod và EndpointSlices |
| Lệnh `-A -o json` rất chậm/nhiều dữ liệu | Client tải nhiều object và xử lý cục bộ | Hạn chế namespace, dùng `-l`/field selector và chỉ chọn dữ liệu cần thiết |
| Kết quả thay đổi giữa hai lần chạy | Controller đang reconcile, rolling update hoặc Pod được thay thế | Đọc UID, timestamps, status, rollout và events |

### Thực hành truy vấn từ rộng đến hẹp

Khi không biết tại sao truy vấn trả kết quả rỗng:

1. Xác nhận context/namespace có đúng không.
2. Liệt kê ít đối tượng không có selector, ví dụ `kubectl -n <NS> get pods --show-labels`.
3. Thêm **một label selector** và xem số đối tượng.
4. Thêm field selector phù hợp với Kind.
5. Cuối cùng mới thêm JSONPath/custom-columns; nếu output trống, thử `-o yaml` hoặc `-o json` trên **một đối tượng**.

Quy trình này giúp phân biệt **không có đối tượng phù hợp** với **đối tượng có nhưng cú pháp hiển thị sai**.

## 11. Hiệu năng, bảo mật và khả năng dùng trong automation

### 11.1. Thu hẹp từ server khi có thể

Với hàng nghìn Pod, ưu tiên:

~~~bash
kubectl -n production get pods -l app=checkout \
  --field-selector='status.phase=Running' \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName'
~~~

Thay vì lấy toàn bộ Pod tất cả namespace và chỉ lọc sau bằng JSONPath. Server-side selectors giúp giảm dữ liệu truyền; tuy nhiên hiệu quả thực tế còn phụ thuộc cách Kubernetes lưu trữ/đánh chỉ mục và điều kiện truy vấn.

### 11.2. Đầu ra dễ đọc chưa chắc phù hợp cho máy xử lý

`custom-columns` tối ưu cho người đọc. Khi một script cần dữ liệu có cấu trúc ổn định, nên ưu tiên:

~~~bash
kubectl -n production get pods -l app=checkout -o json
~~~

Sau đó phân tích bằng thư viện JSON hoặc `jq` trong hệ thống automation. Tránh dùng `grep`/`awk` để cắt từ output mặc định của `kubectl get` trong chương trình quan trọng: cột mặc định và khoảng trắng có thể thay đổi, trường thiếu khiến việc tách cột sai.

Với `kubectl get -o json` hoặc YAML, luôn xem xét rủi ro lộ thông tin khi log, copy hoặc lưu trữ đầu ra. Đặc biệt các object `Secret` có trường data mã hóa base64 **không phải bảo vệ bí mật bằng mã hóa**. Chỉ truy xuất và ghi log những trường cần dùng.

### 11.3. Không dùng kết quả `get` làm cơ chế đồng bộ duy nhất

Controller liên tục điều hòa trạng thái; các tài nguyên có thể biến mất hoặc được tạo mới giữa hai lệnh. Một snapshot `kubectl get` là **ảnh chụp tại thời điểm truy vấn**, không phải bảo đảm bất biến. Trong script triển khai, dùng cơ chế chờ điều kiện khi thích hợp:

~~~bash
kubectl -n production rollout status deployment/<DEPLOYMENT_NAME>
kubectl -n production wait --for=condition=Ready pod -l app=checkout --timeout=120s
~~~

**Giới hạn:** `wait` chỉ áp dụng cho các đối tượng được chọn tại thời điểm xử lý và điều kiện được theo dõi; nếu Pod bị thay mới sau đó, kết quả chờ trước không bảo đảm Deployment luôn khỏe. Với workload managed, `rollout status` và theo dõi `Deployment.status`/SLO thường phù hợp hơn để xác nhận rollout.

### 11.4. Lọc không thay cho phân quyền và an toàn vận hành

Đừng xem label selector như cơ chế cách ly bảo mật. Một Service có thể chọn Pod thông qua label; RBAC lại quyết định quyền với API, còn NetworkPolicy/đường mạng kiểm soát một số loại lưu lượng. Các cơ chế này giải quyết các vấn đề khác nhau.

Trong multi-cluster hoặc CI/CD, nên ghi tường minh `--context` và `--namespace` ở những lệnh có thể thay đổi trạng thái. Trước khi thực hiện thao tác phá hủy trên một tập được chọn bằng label, **liệt kê chính xác tập đối tượng đó** và kiểm tra chính sách controller/finalizer; xóa Pod do Deployment quản lý có thể chỉ khiến chúng được tạo lại.

## 12. Câu hỏi tự kiểm tra

**1. Vì sao `kubectl get pods -l 'environment!=production'` có thể trả Pod không gắn label `environment`?**  
Vì điều kiện khác trong label selector cũng có thể khớp khi khóa vắng mặt. Nếu cần khóa phải tồn tại, dùng `environment,environment!=production`.

**2. Cần tìm Pod gán vào node `worker-3`. Dùng `-l spec.nodeName=worker-3` có đúng không?**  
Không. `spec.nodeName` là field, nên dùng `--field-selector='spec.nodeName=worker-3'`.

**3. Vì sao `kubectl get pods --field-selector=status.phase=Running` vẫn có Pod ứng dụng chưa sẵn sàng?**  
`status.phase` chỉ thể hiện phase của Pod; container có thể chưa Ready hoặc probe còn thất bại. Cần xem conditions, containerStatuses và status workload.

**4. Một Service có selector `app=web` nhưng không có metadata label `app=web`. Lệnh `kubectl get services -l app=web` có tìm ra nó không?**  
Không chỉ dựa trên `spec.selector`. `-l` lọc **metadata.labels của Service**, không lọc nội dung selector mà Service dùng để chọn Pod.

**5. Dùng `-o jsonpath='{.items[*].metadata.name}'` không có dòng mới giữa các tên. Sửa ra sao?**  
Dùng vòng lặp `{range .items[*]}{.metadata.name}{"\n"}{end}` hoặc chọn bảng `custom-columns`.

**6. API server báo lỗi vì `spec.containers[0].image` không hỗ trợ field selector. Có thể vẫn xem image không?**  
Có. Dùng `-o custom-columns='NAME:.metadata.name,IMAGES:.spec.containers[*].image'` hoặc JSONPath trên Pod.

**7. Khi nào nên dùng `-o json` thay `custom-columns`?**  
Khi automation cần cấu trúc dữ liệu đầy đủ, xử lý trường vắng mặt có quy tắc hoặc nhiều tầng dữ liệu phức tạp. `custom-columns` thuận tiện để đọc trực tiếp; JSON phù hợp hơn cho parser.

## 13. Tóm tắt lệnh và tài liệu tham khảo

| Nhu cầu | Mẫu lệnh |
| --- | --- |
| Chọn theo label | `kubectl -n <NS> get pods -l app=web` |
| Chọn nhiều giá trị | `kubectl -n <NS> get pods -l 'env in (prod,staging)'` |
| Chọn theo field | `kubectl -n <NS> get pods --field-selector=status.phase=Pending` |
| Kết hợp label + field | `kubectl -n <NS> get pods -l app=web --field-selector=status.phase=Running` |
| In labels | `kubectl -n <NS> get pods --show-labels` |
| In cột labels | `kubectl -n <NS> get pods -L app -L env` |
| In tên theo JSONPath | `kubectl -n <NS> get pods -o jsonpath='{.items[*].metadata.name}'` |
| In bảng tự chọn | `kubectl -n <NS> get pods -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName'` |
| Sắp xếp theo thời gian tạo | `kubectl -n <NS> get pods --sort-by=.metadata.creationTimestamp` |
| Xác minh context | `kubectl config current-context` |

Tài liệu chính thức để tra cú pháp và giới hạn:

- [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — label, toán tử và set-based selector.
- [Field Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/field-selectors/) — các trường hỗ trợ và giới hạn theo resource.
- [JSONPath Support](https://kubernetes.io/docs/reference/kubectl/jsonpath/) — cú pháp JSONPath trong `kubectl`, `range`, filter, escape và các giới hạn.
- [kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/) — `--selector`, `--field-selector`, định dạng `-o`, `custom-columns` và `--sort-by`.
- [Configure Access to Multiple Clusters](https://kubernetes.io/docs/tasks/access-application-cluster/configure-access-multiple-clusters/) — context/kubeconfig trong môi trường nhiều cluster.

**Điều cần ghi nhớ:** trước tiên chọn đúng **cluster và namespace**, dùng **label/field selector** để giảm số đối tượng phù hợp, rồi dùng **JSONPath/custom-columns** để đọc đúng các trường cần thiết. Với Kubernetes, mọi kết quả `get` là dữ liệu quan sát được tại một thời điểm; muốn kết luận workload khỏe mạnh phải kết hợp desired state, conditions, events và trạng thái controller thay vì chỉ nhìn một cột trạng thái.
