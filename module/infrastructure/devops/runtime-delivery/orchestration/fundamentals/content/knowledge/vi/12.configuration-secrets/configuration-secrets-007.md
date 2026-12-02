# Đánh giá khi nào cập nhật cấu hình cần reload hoặc tạo workload mới

Ứng dụng trong cluster thường nhận cấu hình và thông tin xác thực từ ConfigMap, Secret, biến môi trường hoặc tệp được mount. Khi các giá trị này thay đổi, Kubernetes có thể cung cấp dữ liệu mới cho một số cách cấu hình, nhưng tiến trình đang chạy không phải lúc nào cũng tự nhận và áp dụng giá trị mới.

Quyết định **reload cấu hình** hay **tạo workload mới** phụ thuộc vào cách ứng dụng đọc cấu hình và cách Kubernetes đưa dữ liệu vào container. Nếu ứng dụng hỗ trợ đọc lại tệp hoặc nhận tín hiệu reload, có thể cập nhật mà không cần thay Pod trong một số trường hợp. Nếu cấu hình được đưa vào qua biến môi trường, hoặc ứng dụng chỉ đọc cấu hình lúc khởi động, cần tạo lại container/Pod để tiến trình nhận giá trị mới.

## 1. Phân biệt nguồn cấu hình, dữ liệu được cung cấp và trạng thái trong tiến trình

Khi một giá trị cấu hình thay đổi, có ba bước riêng biệt:

1. **Nguồn cấu hình được cập nhật:** ConfigMap, Secret hoặc hệ thống quản lý cấu hình có giá trị mới.
2. **Dữ liệu đến container:** kubelet cập nhật volume được mount, hoặc Pod mới được tạo với biến môi trường mới.
3. **Ứng dụng áp dụng giá trị:** tiến trình đọc lại tệp, nhận signal, gọi API reload hoặc khởi động lại để nạp cấu hình.

Ba bước này không diễn ra đồng thời. ConfigMap được cập nhật không có nghĩa ứng dụng đã sử dụng giá trị mới. Tương tự, file trong volume đã thay đổi cũng không bảo đảm tiến trình đã đọc lại file hoặc thay đổi cấu hình trong bộ nhớ.

| Câu hỏi | Nếu câu trả lời là có | Hành động thường phù hợp |
| --- | --- | --- |
| Ứng dụng đọc cấu hình từ file được mount và hỗ trợ watch/reload? | File có thể được cập nhật khi kubelet đồng bộ volume | Chờ cập nhật rồi yêu cầu ứng dụng reload, đồng thời xác minh đã áp dụng |
| Ứng dụng đọc cấu hình từ biến môi trường? | Giá trị được chụp khi container khởi động | Tạo container/Pod mới để nhận giá trị mới |
| Ứng dụng chỉ đọc cấu hình một lần lúc khởi động? | Thay file không đổi cấu hình trong bộ nhớ | Restart workload hoặc dùng cơ chế reload do ứng dụng cung cấp |
| Cấu hình thay đổi ảnh hưởng cấu trúc listener, thư viện hoặc runtime không thể thay nóng? | Reload có thể không đủ | Tạo workload mới theo rollout có kiểm soát |
| Secret mới cần thay chứng chỉ hoặc credential trong connection pool? | Ứng dụng cần nạp credential và tạo kết nối mới | Reload có kiểm soát hoặc rollout, sau đó xác minh kết nối và thu hồi credential cũ |

## 2. ConfigMap và Secret cung cấp dữ liệu theo cách nào?

### 2.1. ConfigMap dành cho cấu hình không bí mật

ConfigMap lưu các giá trị cấu hình không cần giữ bí mật, chẳng hạn tên môi trường, endpoint dịch vụ, tham số tính năng hoặc tệp cấu hình. ConfigMap có thể cung cấp dữ liệu cho container qua biến môi trường hoặc volume.

Ví dụ ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-config
data:
  LOG_LEVEL: "info"
  FEATURE_SEARCH: "true"
  app.yaml: |
    server:
      port: 8080
    database:
      host: db.data.svc.cluster.local
      port: 5432
```

Không lưu mật khẩu, token, private key hoặc dữ liệu xác thực trong ConfigMap. Những giá trị này thuộc Secret hoặc hệ thống quản lý bí mật chuyên dụng.

### 2.2. Secret dành cho dữ liệu nhạy cảm

Secret lưu thông tin như mật khẩu, token, chứng chỉ hoặc khóa. Kubernetes hỗ trợ đưa Secret vào container qua biến môi trường hoặc volume.

Ví dụ Secret dạng khai báo với giá trị được mã hóa Base64 để biểu diễn trong YAML:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: api-credentials
type: Opaque
data:
  username: YXBpLXVzZXI=
  password: cGxhY2Vob2xkZXItcGFzc3dvcmQ=
```

Base64 chỉ là cách mã hóa biểu diễn, không phải mã hóa bảo mật. Không đưa secret thật vào Git hoặc ví dụ tài liệu. Trong môi trường thực tế, nên dùng công cụ quản lý bí mật và quy trình cấp phát phù hợp, đồng thời cấu hình mã hóa dữ liệu Secret khi lưu trong etcd.

### 2.3. Cung cấp qua biến môi trường

Pod có thể tham chiếu một key trong ConfigMap hoặc Secret:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: api-config
        key: LOG_LEVEL
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: api-credentials
        key: password
```

Khi container khởi động, runtime thiết lập environment cho tiến trình. Nếu ConfigMap hoặc Secret thay đổi sau đó, environment của tiến trình đang chạy không được cập nhật. Pod mới được tạo sau khi nguồn dữ liệu thay đổi sẽ nhận giá trị mới.

Điều này cũng đúng khi dùng `envFrom` để nạp nhiều key. Nếu một ứng dụng lấy cấu hình từ biến môi trường, cần rollout workload để các container mới được tạo với environment mới.

### 2.4. Cung cấp qua volume

ConfigMap hoặc Secret có thể được mount thành tệp trong container:

```yaml
volumes:
  - name: app-config
    configMap:
      name: api-config
containers:
  - name: api
    image: example/api:1.0
    volumeMounts:
      - name: app-config
        mountPath: /etc/api-config
        readOnly: true
```

Các key trong ConfigMap trở thành tệp trong thư mục mount. Khi ConfigMap được cập nhật, kubelet có thể cập nhật nội dung volume sau một khoảng trễ đồng bộ. Secret volume có hành vi cập nhật tương tự khi Secret được cập nhật.

Ứng dụng phải tự đọc lại tệp hoặc có cơ chế reload. Nếu ứng dụng chỉ đọc `/etc/api-config/app.yaml` lúc khởi động rồi giữ toàn bộ cấu hình trong bộ nhớ, nội dung file mới không tự thay đổi trạng thái trong tiến trình.

## 3. Khi nào mounted volume được cập nhật?

Với ConfigMap/Secret volume được mount theo cách thông thường, kubelet đồng bộ dữ liệu mới xuống node theo chu kỳ và cơ chế cache. Thời gian để thay đổi xuất hiện trong container phụ thuộc cấu hình kubelet, cache strategy và chu kỳ đồng bộ; không nên giả định thay đổi có hiệu lực tức thời.

Kubelet thường triển khai volume theo cơ chế cập nhật nguyên tử: thư mục dữ liệu mới được chuẩn bị và liên kết `..data` được chuyển sang phiên bản mới. Vì vậy, ứng dụng nên mở lại tệp theo đường dẫn sau khi phát hiện thay đổi thay vì giữ file descriptor cũ mãi mãi.

Nếu ứng dụng dùng file watcher, cần kiểm tra cách watcher theo dõi thư mục và symlink. Một watcher chỉ theo dõi inode của file cũ có thể không nhận ra file mới đã được thay thế. Cách triển khai an toàn thường là theo dõi thư mục mount, nhận biết thay đổi, mở lại file, parse toàn bộ cấu hình mới và chỉ áp dụng nếu validation thành công.

### 3.1. `subPath` không nhận cập nhật tự động

Khi mount một key của ConfigMap hoặc Secret bằng `subPath`, nội dung mount không được cập nhật khi nguồn ConfigMap/Secret thay đổi. Nếu workload dùng `subPath`, cần tạo lại Pod hoặc đổi sang cách mount volume thông thường nếu ứng dụng cần nhận thay đổi mà không restart.

Ví dụ mount một file bằng `subPath`:

```yaml
volumeMounts:
  - name: app-config
    mountPath: /etc/api/app.yaml
    subPath: app.yaml
    readOnly: true
```

Trong ví dụ này, không nên chờ file trong container tự đổi khi ConfigMap thay đổi. Hãy lên kế hoạch rollout Pod hoặc thay đổi cách mount.

### 3.2. `immutable: true`

ConfigMap và Secret có thể được đánh dấu `immutable: true`. Khi đó dữ liệu không thể được chỉnh sửa sau khi tạo. Cách này giảm nguy cơ thay đổi ngoài ý muốn và có thể giảm tải watch cho kubelet/API server.

Nếu nội dung cần thay đổi, tạo một ConfigMap/Secret mới với tên hoặc version mới, cập nhật tham chiếu trong Pod template rồi rollout workload. Không nên dùng cùng một tên mutable cho nhiều phiên bản cấu hình quan trọng nếu cần rollback đáng tin cậy.

## 4. Reload nóng và restart workload khác nhau thế nào?

### 4.1. Reload nóng (hot reload)

Reload nóng là quá trình ứng dụng đọc lại cấu hình trong khi tiến trình vẫn chạy. Cơ chế có thể là:

- Theo dõi file cấu hình thay đổi.
- Nhận signal như `SIGHUP` và đọc lại cấu hình.
- Nhận lệnh qua admin endpoint hoặc API nội bộ.
- Dùng sidecar/agent thông báo cho ứng dụng khi cấu hình được cập nhật.

Reload chỉ phù hợp nếu ứng dụng hỗ trợ và có thể áp dụng cấu hình an toàn. Ứng dụng nên parse và validate toàn bộ cấu hình mới trước khi thay cấu hình đang dùng. Nếu cấu hình mới sai, giữ cấu hình cũ và ghi log lỗi; tránh áp dụng một phần rồi khiến tiến trình ở trạng thái không nhất quán.

Không phải mọi loại cấu hình đều có thể reload. Ví dụ thay port listener, cấu trúc thread pool, driver, thư viện TLS hoặc thiết lập được tạo khi khởi động có thể yêu cầu khởi tạo lại thành phần hoặc restart tiến trình.

### 4.2. Restart tiến trình hoặc container

Restart là kết thúc tiến trình/container rồi khởi động lại. Nó phù hợp khi:

- Ứng dụng chỉ đọc cấu hình lúc khởi động.
- Cấu hình được cung cấp qua environment variables.
- Thay đổi ảnh hưởng thành phần chỉ khởi tạo một lần.
- Cần thay toàn bộ credential, chứng chỉ hoặc connection pool theo quy trình có kiểm soát.
- Không có cơ chế reload đáng tin cậy.

Restart container trong cùng Pod và thay Pod là hai mức hành động khác nhau. Kubelet có thể khởi động lại container theo restart policy; Pod có thể giữ UID và node. Rollout Deployment thường tạo Pod mới, có UID mới, được scheduler gán node và nhận lại cấu hình theo Pod template.

### 4.3. Rollout Deployment

Deployment quản lý ReplicaSet và Pod. Khi Pod template thay đổi, Deployment tạo ReplicaSet mới và thay thế Pod theo chiến lược rollout. Thay đổi ConfigMap/Secret được tham chiếu không tự động làm Pod template thay đổi, nên Deployment không nhất thiết rollout chỉ vì dữ liệu ConfigMap/Secret đổi.

Có thể kích hoạt rollout bằng cách thay version của ConfigMap/Secret trong Pod template hoặc thêm annotation checksum. Ví dụ:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<sha256-of-config-content>"
    spec:
      containers:
        - name: api
          image: example/api:1.0
          envFrom:
            - configMapRef:
                name: api-config-v3
```

Khi nội dung cấu hình đổi, hệ thống build/deploy có thể tính lại checksum hoặc cập nhật tên ConfigMap versioned. Pod template thay đổi, khiến Deployment tạo ReplicaSet mới. Giá trị checksum trong ví dụ là placeholder; pipeline cần tính từ nội dung cấu hình thực tế, không dùng chuỗi cố định.

Có thể yêu cầu rollout thủ công:

```bash
kubectl rollout restart deployment/api -n production
kubectl rollout status deployment/api -n production
```

`rollout restart` cập nhật annotation trong Pod template để kích hoạt rollout. Pod mới sẽ đọc dữ liệu ConfigMap/Secret đang được tham chiếu tại thời điểm tạo. Trước khi rollout, cần xác nhận cấu hình mới hợp lệ và readiness probe phản ánh đúng khả năng phục vụ.

## 5. Quyết định reload hay rollout theo cách cung cấp cấu hình

| Cách cung cấp | Nguồn thay đổi có tự đến container đang chạy? | Tiến trình tự áp dụng? | Hành động thường cần |
| --- | --- | --- | --- |
| ConfigMap qua environment variable | Không | Không | Rollout Pod/container |
| Secret qua environment variable | Không | Không | Rollout Pod/container |
| ConfigMap volume thông thường | Có, sau chu kỳ đồng bộ kubelet | Không, trừ khi app hỗ trợ reload | Chờ file cập nhật rồi reload; nếu app không hỗ trợ thì rollout |
| Secret volume thông thường | Có, sau chu kỳ đồng bộ kubelet | Không, trừ khi app hỗ trợ reload | Reload credential/certificate hoặc rollout |
| ConfigMap/Secret volume dùng `subPath` | Không tự cập nhật | Không | Rollout Pod hoặc đổi cách mount |
| ConfigMap/Secret `immutable: true` | Không thể sửa dữ liệu tại chỗ | Không | Tạo resource version mới và cập nhật Pod template |
| External secret/config agent ghi file | Tùy agent và cách mount | Tùy ứng dụng | Dùng watcher/reload hoặc restart theo thiết kế agent |

Đừng quyết định chỉ dựa vào loại resource. Cần biết ứng dụng đọc dữ liệu bằng cách nào, có hỗ trợ reload hay không, và cấu hình mới có thể áp dụng khi tiến trình vẫn đang phục vụ không.

## 6. Rotation Secret và chứng chỉ

Rotation là thay credential hoặc key định kỳ hoặc sau sự cố. Quy trình cần tránh khoảng thời gian ứng dụng không thể xác thực với dịch vụ phụ thuộc.

Một quy trình rotation có thể gồm:

1. Tạo credential mới ở hệ thống đích, đồng thời cho phép credential cũ tiếp tục hoạt động trong khoảng chuyển tiếp nếu hệ thống hỗ trợ.
2. Cập nhật Secret hoặc nguồn secret manager bằng credential mới.
3. Chờ volume cập nhật hoặc rollout Pod nếu credential được nạp qua environment variable/ứng dụng chỉ đọc lúc khởi động.
4. Yêu cầu ứng dụng nạp credential mới, tạo lại connection pool hoặc TLS context khi cần.
5. Xác minh request mới, kết nối database và tác vụ nền đều dùng được credential mới.
6. Thu hồi credential cũ sau khi tất cả consumer đã chuyển đổi.

Nếu revoke credential cũ trước khi mọi Pod nạp giá trị mới, một số replica có thể tiếp tục dùng credential cũ và lỗi xác thực. Với chứng chỉ TLS, cập nhật file certificate không tự động khiến server đang chạy reload certificate; cần dùng API reload của server hoặc rollout Pod.

Secret rotation cũng cần tính tới client cache, connection pool, session đã thiết lập và thời hạn token. Thay file không nhất thiết làm các kết nối hiện có đổi danh tính ngay lập tức.

## 7. Bảo vệ ConfigMap, Secret và tiến trình

### 7.1. Quyền truy cập tối thiểu

RBAC kiểm soát ai có thể đọc hoặc thay đổi ConfigMap/Secret qua Kubernetes API. Quyền `get`, `list` hoặc `watch` Secret có thể làm lộ nhiều dữ liệu nhạy cảm trong namespace. Cấp quyền theo namespace và vai trò cụ thể; tránh cấp quyền đọc mọi Secret nếu workload hoặc người vận hành chỉ cần một số Secret.

Pod chỉ nên mount Secret cần thiết vào đúng container cần dùng. Không đưa toàn bộ Secret vào mọi container qua `envFrom` nếu chỉ một tiến trình cần một key. Tránh in environment, nội dung Secret hoặc command chứa credential ra log và hệ thống giám sát.

### 7.2. Mã hóa khi lưu trữ và truyền tải

Secret được lưu trong etcd; Base64 không phải mã hóa. Cần cấu hình encryption at rest cho dữ liệu nhạy cảm trong datastore, kiểm soát backup etcd và giới hạn quyền truy cập node/control plane. Khi dùng external secret manager, cần bảo vệ danh tính workload và kênh giao tiếp tới dịch vụ đó.

Thông tin xác thực nên được truyền qua kênh bảo mật, xoay vòng định kỳ và thu hồi khi không còn cần. Secret trong file cũng cần quyền filesystem phù hợp; chỉ mount read-only không thay thế việc giới hạn người dùng/process có thể đọc.

### 7.3. ConfigMap không phải nơi lưu dữ liệu nghiệp vụ

ConfigMap phù hợp với cấu hình triển khai. Không dùng nó làm kho dữ liệu động, database, cache nghiệp vụ hoặc nơi lưu file người dùng. Dữ liệu có yêu cầu độ bền, transaction hoặc cập nhật thường xuyên nên thuộc hệ thống dữ liệu phù hợp.

## 8. Ví dụ tổng hợp: ứng dụng API có cấu hình reload

Giả sử API đọc `/etc/api-config/app.yaml` và hỗ trợ reload khi nhận `SIGHUP`. ConfigMap được mount thành volume thông thường, không dùng `subPath`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-config
data:
  app.yaml: |
    logLevel: info
    requestTimeout: 3s
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: example/api:1.0
          volumeMounts:
            - name: config
              mountPath: /etc/api-config
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: api-config
```

Sau khi ConfigMap thay đổi, kubelet cập nhật volume theo chu kỳ. Ứng dụng cần theo dõi thay đổi thư mục hoặc nhận tín hiệu reload, mở lại file, kiểm tra cấu hình và áp dụng thành công. Nếu ứng dụng không có cơ chế reload, hãy dùng rollout để thay Pod.

Quy trình kiểm tra có thể là:

```bash
kubectl get configmap api-config -n production -o yaml
kubectl describe pod <pod-name> -n production
kubectl exec <pod-name> -n production -- cat /etc/api-config/app.yaml
kubectl rollout restart deployment/api -n production
kubectl rollout status deployment/api -n production
```

Không dùng `kubectl exec ... cat` để in file chứa credential hoặc Secret trong môi trường thật. Với cấu hình nhạy cảm, xác minh bằng hash, metadata hoặc log đã được lọc thay vì hiển thị giá trị.

## 9. Lỗi thường gặp khi cập nhật cấu hình

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| ConfigMap mới nhưng ứng dụng vẫn dùng giá trị cũ | Ứng dụng chưa reload; cấu hình được đọc lúc khởi động | Xác minh file trong container và cơ chế reload; rollout nếu cần |
| Environment variable không đổi sau khi sửa ConfigMap/Secret | Environment chỉ được thiết lập khi container tạo | Tạo Pod/container mới bằng rollout |
| File mount không đổi | Kubelet chưa đồng bộ, mount dùng `subPath`, hoặc đang xem nhầm đường dẫn | Kiểm tra cách mount, chu kỳ cập nhật và tên key |
| File đã đổi nhưng ứng dụng vẫn dùng cấu hình cũ | Ứng dụng giữ config trong bộ nhớ hoặc watcher không theo dõi đúng symlink | Thực hiện reload, mở lại file hoặc rollout |
| Pod mới khởi động với giá trị cũ | Pod tham chiếu ConfigMap/Secret cũ hoặc deploy chưa cập nhật reference | Kiểm tra Pod template, resource name và revision |
| Một số replica dùng credential cũ | Rotation chưa hoàn tất hoặc rollout chưa xong | Theo dõi từng Pod, connection pool và thời điểm revoke credential cũ |
| Rollback Deployment nhưng cấu hình vẫn mới | ConfigMap mutable cùng tên đã bị sửa; rollback chỉ khôi phục Pod template | Dùng ConfigMap/Secret versioned để khôi phục chính xác nội dung |
| Reload thất bại một phần | App áp dụng config từng trường trước khi validation hoàn tất | Parse/validate toàn bộ rồi thay config snapshot nguyên tử |

## 10. Quy trình lựa chọn hành động

Khi nhận yêu cầu thay đổi cấu hình, thực hiện theo thứ tự:

1. **Xác định nguồn:** giá trị nằm trong ConfigMap, Secret, environment, file image hay external secret/config manager?
2. **Xác định cách đưa vào Pod:** environment variable, volume thông thường, `subPath` hay agent ghi file?
3. **Xác định hành vi ứng dụng:** đọc lúc startup, watch file, nhận signal, gọi admin API hay tự định kỳ đọc lại?
4. **Đánh giá phạm vi thay đổi:** thay đổi có thể áp dụng nóng không, có cần mở listener/connection mới hoặc tái khởi tạo thư viện không?
5. **Chọn reload hoặc rollout:** dùng reload nếu ứng dụng hỗ trợ an toàn; tạo Pod mới nếu cần environment mới hoặc khởi tạo lại tiến trình.
6. **Kiểm tra readiness và rollout:** xác minh Pod mới Ready, endpoint được cập nhật và lỗi không tăng.
7. **Kiểm tra khả năng rollback:** lưu phiên bản cấu hình trước đó; dùng resource versioned nếu cần khôi phục đúng dữ liệu.
8. **Với Secret, hoàn tất rotation:** xác minh consumer mới hoạt động rồi mới thu hồi credential cũ.

## 11. Các lệnh Kubernetes hữu ích

```bash
# Xem ConfigMap và Secret metadata (tránh in dữ liệu Secret)
kubectl get configmap -n <namespace>
kubectl get secret -n <namespace>

# Xem Pod template đang tham chiếu nguồn cấu hình nào
kubectl get deployment api -n <namespace> -o yaml

# Kiểm tra Pod mount volume và trạng thái container
kubectl describe pod <pod-name> -n <namespace>

# Xem rollout và các ReplicaSet
kubectl rollout status deployment/api -n <namespace>
kubectl rollout history deployment/api -n <namespace>
kubectl get rs,pods -n <namespace>

# Tạo rollout để container nhận environment hoặc cấu hình startup mới
kubectl rollout restart deployment/api -n <namespace>
```

Khi dùng các lệnh `get -o yaml` hoặc `describe`, cần tránh chia sẻ output có thể chứa thông tin nhạy cảm. Không đưa Secret data vào ticket, chat hoặc log công khai.

## 12. Bài thực hành

### Bài 1: So sánh environment và volume

Tạo một ConfigMap có `LOG_LEVEL=info`, cung cấp một lần qua environment variable và một lần qua volume. Chạy Pod thử nghiệm rồi thay ConfigMap thành `debug`.

Quan sát: Environment trong container cũ có đổi không? File volume có đổi sau một khoảng thời gian không? Ứng dụng có tự đổi hành vi nếu không có reload không?

### Bài 2: Quan sát `subPath`

Mount một key ConfigMap bằng `subPath`, cập nhật ConfigMap rồi so sánh nội dung trong container với mount volume thông thường. Ghi lại cách khắc phục nếu ứng dụng cần nhận file mới.

### Bài 3: Kích hoạt rollout bằng checksum hoặc resource version

Tạo Deployment tham chiếu ConfigMap versioned. Thay nội dung bằng một resource version mới và cập nhật Pod template. Quan sát ReplicaSet mới, readiness và việc Pod cũ được thay thế.

### Bài 4: Thiết kế Secret rotation

Vẽ quy trình thay mật khẩu database với giai đoạn credential cũ và mới cùng tồn tại. Đánh dấu thời điểm Secret cập nhật, ứng dụng reload/restart, connection pool được tạo lại, xác minh kết nối và credential cũ bị thu hồi.

Không dùng credential thật trong lab hoặc commit Secret vào repository. Dùng giá trị giả lập và namespace thử nghiệm.

## 13. Checklist trước khi cập nhật

- [ ] Giá trị thay đổi là cấu hình không bí mật hay thông tin xác thực?
- [ ] Nguồn là ConfigMap, Secret hay external manager?
- [ ] Ứng dụng nhận dữ liệu qua environment hay volume?
- [ ] Volume có dùng `subPath` không?
- [ ] ConfigMap/Secret có `immutable: true` không?
- [ ] Kubelet đã cập nhật dữ liệu mount chưa?
- [ ] Ứng dụng có hỗ trợ watch/reload và validation an toàn không?
- [ ] Thay đổi có yêu cầu restart tiến trình hoặc tạo Pod mới không?
- [ ] Deployment có cơ chế trigger rollout khi config version thay đổi không?
- [ ] Readiness probe và chiến lược rollout có bảo đảm dịch vụ liên tục không?
- [ ] Có phiên bản cấu hình trước để rollback chính xác không?
- [ ] Secret rotation có thời gian chuyển tiếp và xác minh trước khi revoke credential cũ không?
- [ ] RBAC, encryption at rest, quyền file và log có bảo vệ dữ liệu nhạy cảm không?

Người học nắm vững chủ đề khi có thể lần theo đường đi của cấu hình từ nguồn tới container và tiến trình, phân biệt cập nhật volume với việc ứng dụng áp dụng cấu hình, và chọn được reload hoặc rollout dựa trên cách nạp cấu hình cùng khả năng của ứng dụng. Đây là kỹ năng cần thiết để triển khai thay đổi an toàn, xoay vòng secrets và vận hành workload ổn định trên cluster.
