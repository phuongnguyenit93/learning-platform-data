# Truy vết phiên bản cấu hình đang được một workload sử dụng

## 1. Vì sao cần biết workload đang dùng phiên bản cấu hình nào?

Trong cluster Kubernetes, một Deployment có thể có nhiều replica chạy cùng image nhưng không nhất thiết đang sử dụng cùng một phiên bản cấu hình. Điều này có thể xảy ra khi rollout chưa hoàn tất, ConfigMap hoặc Secret được cập nhật trong lúc một số Pod vẫn chạy, volume được cập nhật nhưng ứng dụng chưa reload, hoặc ứng dụng lấy cấu hình động từ một dịch vụ bên ngoài.

Khi một request lỗi, câu hỏi không chỉ là “Pod đang chạy image nào?” mà còn là:

- Pod được tạo từ revision nào của Deployment?
- Pod tham chiếu ConfigMap và Secret nào?
- Những object đó đã thay đổi vào thời điểm nào?
- Container nhận cấu hình qua environment variable hay file mount?
- Ứng dụng đã nạp cấu hình ở thời điểm nào và đang sử dụng revision nào?
- Nếu cấu hình đến từ dịch vụ ngoài, ứng dụng đang dùng snapshot/version nào?

Cần phân biệt bốn lớp thông tin:

1. **Cấu hình mong muốn:** phiên bản được khai báo trong Git, Helm values hoặc manifest triển khai.
2. **Cấu hình Kubernetes tham chiếu:** tên ConfigMap/Secret, key, volume và annotation trong Pod template.
3. **Dữ liệu đã phân phối tới container:** environment variables tại lúc tạo container hoặc file projection hiện có trong volume.
4. **Cấu hình ứng dụng đang áp dụng:** nội dung process đã đọc, validate và nạp vào bộ nhớ; có thể khác file vừa được cập nhật nếu ứng dụng chưa reload.

Một quy trình truy vết tốt cần nối được các lớp này mà không làm lộ giá trị bí mật.

## 2. Các loại revision không có cùng ý nghĩa

Kubernetes và hệ thống triển khai có nhiều định danh phiên bản. Không nên dùng một trường duy nhất để kết luận toàn bộ workload đang chạy cùng cấu hình.

| Định danh | Mô tả | Dùng để truy vết điều gì? |
|---|---|---|
| Image tag/digest | Phiên bản image container; digest xác định nội dung image cụ thể | Mã ứng dụng và thư viện đi kèm |
| Deployment revision | Revision của lịch sử rollout Deployment | Thay đổi Pod template được Deployment ghi nhận |
| ReplicaSet revision | Revision gắn với ReplicaSet do Deployment quản lý | Nhóm Pod được tạo từ một Pod template |
| `pod-template-hash` | Nhãn hash do Deployment controller dùng để phân biệt ReplicaSet | Nhận diện nhóm Pod theo template |
| ConfigMap/Secret name | Tên object được Pod tham chiếu | Nguồn cấu hình được khai báo |
| `metadata.resourceVersion` | Token phiên bản của object trong Kubernetes API | Theo dõi thay đổi API/watch và concurrency |
| Config revision do tổ chức đặt | Mã version, commit ID hoặc revision được gắn vào metadata | Ý nghĩa phiên bản nội dung theo quy ước của tổ chức |
| External config revision/ETag | Định danh snapshot do dịch vụ cấu hình trả về | Bản cấu hình động ứng dụng thực sự nhận |

### Deployment revision không phải ConfigMap revision

`kubectl rollout history deployment/orders-api` cho biết lịch sử thay đổi Pod template của Deployment. Nếu ConfigMap được sửa tại cùng một tên nhưng Pod template không đổi, Deployment thường không tạo revision mới chỉ vì dữ liệu ConfigMap thay đổi.

Tương tự, `pod-template-hash` phân biệt các Pod template của ReplicaSet. Nếu hai revision cùng tham chiếu `orders-config` nhưng nội dung ConfigMap đã bị sửa tại chỗ, hash Pod template không cho biết Pod đã đọc nội dung nào.

### resourceVersion không phải version nghiệp vụ

`metadata.resourceVersion` là giá trị do API server quản lý, dùng cho watch và kiểm soát cập nhật. Nó là giá trị opaque; không nên phân tích như số thứ tự, so sánh số học hoặc dùng làm revision cấu hình mà người vận hành có thể diễn giải. Nó cũng không lưu lịch sử nội dung cũ của object.

Có thể ghi lại resourceVersion để hỗ trợ đối chiếu sự kiện API tại một thời điểm, nhưng nên có một trường revision riêng do pipeline hoặc hệ thống quản lý cấu hình tạo ra, ví dụ `config-revision: "git-8f31c2a"`.

## 3. Truy vết từ Deployment tới Pod đang chạy

Bắt đầu từ workload để tìm revision mong muốn và các ReplicaSet mà Deployment quản lý.

```bash
# Xem image, replica và trạng thái rollout
kubectl get deployment orders-api -n production -o wide

# Xem lịch sử revision của Deployment
kubectl rollout history deployment/orders-api -n production

# Xem chi tiết một revision cụ thể
kubectl rollout history deployment/orders-api -n production --revision=7

# Liệt kê ReplicaSet và số replica
kubectl get rs -n production -l app=orders-api -o wide

# Liệt kê Pod cùng node và trạng thái
kubectl get pods -n production -l app=orders-api -o wide
```

Trong output, đối chiếu:

- Deployment có bao nhiêu replica mong muốn và bao nhiêu replica đã sẵn sàng.
- ReplicaSet nào đang giữ replica hiện tại.
- Annotation `deployment.kubernetes.io/revision` trên ReplicaSet.
- Pod thuộc ReplicaSet nào thông qua owner reference.
- Pod có nhãn `pod-template-hash` nào.

Có thể xem annotation revision của ReplicaSet:

```bash
kubectl get rs -n production -l app=orders-api \
  -o custom-columns=NAME:.metadata.name,REVISION:.metadata.annotations.deployment\.kubernetes\.io/revision,DESIRED:.spec.replicas,READY:.status.readyReplicas
```

Một Deployment trong lúc rollout có thể đồng thời có ReplicaSet cũ và mới. Đây là trạng thái bình thường trong chiến lược RollingUpdate. Khi điều tra một request lỗi, hãy truy vết đúng Pod đã xử lý request đó thay vì chỉ xem Deployment mới nhất.

### Xác định Pod cụ thể

```bash
# Xem Pod metadata, labels và owner references
kubectl get pod <pod-name> -n production -o yaml

# Xem owner và trạng thái Pod
kubectl describe pod <pod-name> -n production

# Lọc các Pod theo template hash nếu đã biết
kubectl get pods -n production -l pod-template-hash=<hash>
```

`metadata.uid` của Pod là định danh duy nhất cho lần tạo object đó. Tên Pod có thể được tái sử dụng sau khi object cũ bị xóa, vì vậy log và trace nên ghi cả Pod name và Pod UID khi cần đối chiếu chính xác.

Khi dùng output YAML của Pod để điều tra, chú ý không phát tán các giá trị environment được khai báo trực tiếp trong manifest. Ưu tiên kiểm tra tên nguồn tham chiếu và metadata; không xuất giá trị Secret ra terminal hoặc log dùng chung.

## 4. Truy vết ConfigMap và Secret được Pod tham chiếu

Pod template có thể nhận cấu hình qua `env`, `envFrom`, `configMap` volume hoặc `secret` volume. Đầu tiên cần biết chính xác Pod đang tham chiếu object nào và ở namespace nào.

Ví dụ Pod template:

```yaml
spec:
  containers:
    - name: api
      env:
        - name: LOG_LEVEL
          valueFrom:
            configMapKeyRef:
              name: orders-config-v5
              key: LOG_LEVEL
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: orders-db-v3
              key: password
      volumeMounts:
        - name: app-config
          mountPath: /etc/orders
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: orders-config-v5
        items:
          - key: application.yaml
            path: application.yaml
```

Ví dụ trên cho biết Pod được cấu hình để tham chiếu `orders-config-v5` và `orders-db-v3`. Nó chưa chứng minh ứng dụng đã nạp file hay đã kết nối thành công bằng credential đó. Với Secret, cần giữ kín nội dung và chỉ truy vết metadata hoặc revision an toàn.

Các lệnh kiểm tra metadata:

```bash
# Xem tên và metadata ConfigMap, không cần in nội dung
kubectl get configmap orders-config-v5 -n production \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion,CREATED:.metadata.creationTimestamp

# Xem metadata Secret mà không in data
kubectl get secret orders-db-v3 -n production \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion,CREATED:.metadata.creationTimestamp

# Xem Pod template tham chiếu ConfigMap/Secret nào
kubectl describe deployment orders-api -n production
```

Không dùng `kubectl get secret -o yaml` hoặc `kubectl describe secret` trong log chia sẻ nếu output có thể tiết lộ key names hoặc thông tin không cần thiết. Không dùng `kubectl get secret -o jsonpath='{.data.password}'` để truy vết; thao tác đó xuất credential đã mã hóa Base64 và có thể bị decode dễ dàng.

### Ghi nhận revision có ý nghĩa

Nên gắn revision do hệ thống triển khai quản lý vào annotation của ConfigMap/Secret, ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-v5
  namespace: production
  annotations:
    platform.example.com/config-revision: "git-8f31c2a"
    platform.example.com/release-id: "release-2026-12-02.3"
data:
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "true"
```

Annotation giúp người vận hành biết object được tạo từ commit hoặc release nào. Đây là metadata theo quy ước của tổ chức; Kubernetes không tự xác thực rằng nội dung data thực sự khớp với commit được ghi trong annotation. Pipeline cần tạo object và annotation từ cùng một artifact bất biến, đồng thời kiểm tra kết quả sau apply.

Với Secret, chỉ gắn một revision ID không nhạy cảm hoặc version ID từ secret manager. Tránh đưa password, token, private key, dữ liệu đã mã hóa Base64 hoặc checksum không có khóa của secret vào annotation/label.

## 5. Vì sao tên object cố định làm truy vết khó hơn?

Nếu Pod template tham chiếu một object có tên cố định, ví dụ `orders-config`, nội dung object có thể thay đổi mà Pod template không đổi.

Điều này dẫn tới hai trường hợp khác nhau:

- **Environment variable:** Kubernetes lấy giá trị từ ConfigMap/Secret khi tạo container. Container đang chạy giữ giá trị môi trường ban đầu; sửa object không thay đổi process environment hiện có.
- **Volume mount:** kubelet có thể cập nhật nội dung volume projection sau một khoảng trễ. File trong container có thể mới hơn hoặc khác với cấu hình mà process đã đọc trước đó. Ứng dụng phải tự reload để áp dụng.

Một object cùng tên vì vậy không chứng minh mọi Pod đã sử dụng cùng một revision nội dung. Nếu cần truy vết chính xác, nên dùng object bất biến có tên/version riêng hoặc một revision ID rõ ràng trong Pod template.

### Immutable và versioned object

ConfigMap và Secret có thể đặt `immutable: true`. Khi dữ liệu cần đổi, tạo object mới với tên mới, rồi cập nhật Pod template để tham chiếu object version mới.

Ví dụ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-v6
  namespace: production
  annotations:
    platform.example.com/config-revision: "git-a921e47"
immutable: true
data:
  LOG_LEVEL: "warn"
  FEATURE_NEW_CHECKOUT: "true"
```

Khi Deployment chuyển từ `orders-config-v5` sang `orders-config-v6`, Pod template thay đổi và Deployment tạo ReplicaSet mới. Nhờ đó, có thể truy ngược từng Pod về tên object cấu hình cụ thể.

Lợi ích của cách làm này:

- Pod cũ tiếp tục tham chiếu object cũ trong khi rollout.
- Pod mới tham chiếu object mới.
- Deployment revision và config revision có thể được liên kết qua Pod template.
- Rollback có thể quay về tên object cũ nếu object đó còn tồn tại và dữ liệu vẫn hợp lệ.
- Không cần dựa vào resourceVersion để suy luận nội dung.

Không xóa object cũ ngay sau rollout nếu còn Pod tham chiếu hoặc cần khả năng rollback. Có thể dọn theo retention policy sau khi xác nhận workload đã chuyển hết và thời gian rollback đã qua.

## 6. Annotation checksum để kích hoạt rollout

Một cách khác là giữ tên ConfigMap cố định nhưng thêm checksum của cấu hình không nhạy cảm vào Pod template. Khi dữ liệu thay đổi, checksum thay đổi và tạo ra một Pod template mới.

Ví dụ minh họa:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    metadata:
      annotations:
        platform.example.com/config-checksum: "sha256:7c2f...example"
    spec:
      containers:
        - name: api
          image: example/orders-api:1.4.0
          envFrom:
            - configMapRef:
                name: orders-config
```

Checksum phải được pipeline tạo từ đúng nội dung cấu hình đã triển khai. Annotation thay đổi làm Deployment tạo revision mới, từ đó có thể truy vết Pod theo rollout revision.

**Không áp dụng checksum công khai theo cách tương tự cho Secret.** Hash không khóa của một secret có thể cho phép suy đoán giá trị nếu secret có entropy thấp, ví dụ password theo từ điển. Dùng một revision ID ngẫu nhiên/opaque do secret manager cấp hoặc một cơ chế HMAC có khóa được bảo vệ nếu cần xác nhận nội dung mà không tiết lộ khả năng dò đoán. Không đưa giá trị Secret hoặc hash dễ dò vào Pod template, label hay log.

## 7. Xác định cấu hình thực tế khi dùng environment variables

Environment variables được hình thành khi container được tạo. Nếu Deployment tham chiếu `configMapKeyRef` hoặc `secretKeyRef`, kubelet lấy giá trị tại thời điểm khởi chạy container.

Sau khi ConfigMap/Secret thay đổi:

- Container đang chạy không tự nhận environment variables mới.
- Pod mới được tạo sau thay đổi có thể nhận giá trị mới nếu vẫn tham chiếu cùng tên object.
- Hai Pod cùng Deployment có thể có environment khác nhau trong giai đoạn rollout hoặc khi object được sửa giữa các lần tạo Pod.

Pod spec ghi tên object và key tham chiếu, nhưng không lưu một bản sao metadata resourceVersion của ConfigMap/Secret đã được dùng để tạo environment. Vì vậy, nếu object cùng tên bị sửa tại chỗ, chỉ nhìn Pod spec sau này không đủ để tái dựng chính xác giá trị đã được process nhận.

Để truy vết:

1. Ghi config revision vào annotation Pod template khi tạo Pod.
2. Ghi thời điểm container start và Pod UID.
3. Ứng dụng ghi revision cấu hình sau khi parse thành công.
4. Tránh log giá trị secret; chỉ ghi tên nguồn và revision an toàn.
5. Dùng object versioned/immutable để liên kết Pod với một nội dung xác định.

Có thể xem thời điểm tạo Pod và container start:

```bash
kubectl get pod <pod-name> -n production \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,CREATED:.metadata.creationTimestamp,NODE:.spec.nodeName,STARTED:.status.containerStatuses[0].state.running.startedAt
```

Lệnh này cho biết thời điểm container bắt đầu, không cho biết đầy đủ giá trị environment đã nhận. Revision phải được ghi lại từ pipeline hoặc ứng dụng.

## 8. Xác định cấu hình thực tế khi dùng file mount

ConfigMap/Secret volume được kubelet cập nhật theo cơ chế projection. Sau khi object thay đổi, nội dung file được mount có thể được cập nhật sau một khoảng trễ; không nên giả định thay đổi xuất hiện đồng thời trên tất cả node/Pod.

Một số điểm quan trọng:

- Ứng dụng đọc file một lần lúc startup có thể tiếp tục dùng cấu hình cũ dù file mount đã được cập nhật.
- Ứng dụng hỗ trợ watch/reload cần theo dõi thay đổi file theo cách tương thích với cơ chế cập nhật volume.
- Mount qua `subPath` không nhận cập nhật tự động từ ConfigMap/Secret.
- Nếu Pod template tham chiếu object versioned/immutable, file mount trong Pod gắn với phiên bản cụ thể và dễ truy vết hơn.

Với file cấu hình không nhạy cảm, có thể kiểm tra nội dung trong Pod bằng quyền phù hợp:

```bash
# Xác minh file cấu hình đã mount tồn tại và thời điểm sửa
kubectl exec -n production <pod-name> -- \
  stat /etc/orders/application.yaml

# Chỉ đọc nội dung nếu file không chứa bí mật
kubectl exec -n production <pod-name> -- \
  cat /etc/orders/application.yaml
```

Không dùng `cat` với file chứa password, token, private key hoặc certificate private. Với file secret, kiểm tra tên file, quyền, thời điểm và trạng thái reload mà không xuất nội dung.

### Phân biệt file hiện tại với cấu hình process đã nạp

Để biết process đang sử dụng gì, ứng dụng nên cung cấp trạng thái cấu hình an toàn, ví dụ endpoint nội bộ hoặc metric chỉ trả về:

- Config revision hoặc release ID.
- Nguồn cấu hình (ConfigMap version, secret version hoặc external provider).
- Thời điểm nạp gần nhất.
- Kết quả validate/reload gần nhất.
- Trạng thái đang dùng revision hiện tại hay last-known-good.

Không trả về toàn bộ cấu hình hoặc giá trị bí mật. Endpoint này cần được bảo vệ bằng authentication/authorization phù hợp và chỉ mở cho hệ thống quan sát hoặc người vận hành có quyền.

## 9. Truy vết cấu hình từ dịch vụ bên ngoài

Khi ứng dụng lấy cấu hình từ một dịch vụ bên ngoài, Pod template chỉ cho biết endpoint/profile hoặc danh tính được dùng để truy cập. Nó không nhất thiết chứa revision nội dung mà provider trả về.

Ứng dụng nên ghi nhận metadata từ response:

- `revision`, `version`, `snapshot_id` hoặc `ETag` do provider cung cấp.
- Tên profile/environment và application ID.
- Thời điểm nhận và thời điểm áp dụng.
- Trạng thái parse/validation.
- Trạng thái cache và revision last-known-good nếu provider tạm thời không truy cập được.

Ví dụ log có cấu trúc, không chứa giá trị cấu hình:

```json
{
  "event": "configuration_loaded",
  "service": "orders-api",
  "environment": "production",
  "config_source": "central-config",
  "config_revision": "snapshot-1842",
  "loaded_at": "2026-12-02T03:15:00Z",
  "validation": "success"
}
```

Nếu provider hỗ trợ ETag, ứng dụng có thể lưu ETag để thực hiện conditional request và xác định nội dung có thay đổi hay không. ETag là định danh do provider định nghĩa; không nên giả định nó có thể so sánh số học hoặc luôn là hash nội dung.

Với secret manager, ghi version ID hoặc lease ID không nhạy cảm. Không log secret value, token truy cập, response body chứa credential hoặc checksum không khóa có thể dùng để dò secret.

## 10. Quan sát phiên bản cấu hình ở cấp workload

Để so sánh các replica, cần có một số trường metadata nhất quán. Ví dụ:

| Trường quan sát | Nguồn | Ý nghĩa |
|---|---|---|
| `deployment_revision` | Annotation trên ReplicaSet hoặc Pod owner chain | Revision rollout |
| `pod_uid` | `metadata.uid` của Pod | Định danh lần tạo Pod |
| `image_digest` | Container image status/runtime | Image thực tế |
| `config_revision` | Pod template annotation hoặc application status | Revision cấu hình được khai báo/đã nạp |
| `config_source` | Pod template hoặc application status | ConfigMap, Secret manager hoặc external service |
| `config_loaded_at` | Ứng dụng | Thời điểm process áp dụng cấu hình |
| `config_reload_status` | Ứng dụng | Thành công, thất bại hoặc đang dùng last-known-good |

Một dashboard có thể nhóm Pod theo Deployment revision và config revision để phát hiện replica lệch phiên bản. Nếu hai Pod có cùng image digest nhưng khác config revision, đó có thể là nguyên nhân khiến hành vi request khác nhau.

Tránh đặt revision có độ phân biệt cao làm label metric nếu số lượng revision tăng liên tục. Có thể ghi revision trong log hoặc trạng thái chi tiết, còn metric chỉ biểu diễn trạng thái thành công/thất bại và số Pod đang lệch revision để tránh cardinality cao.

## 11. Quy trình điều tra khi các replica dùng cấu hình khác nhau

Khi một số request lỗi nhưng chỉ trên một phần replica, thực hiện theo thứ tự:

1. **Xác định Pod xử lý request lỗi.** Dùng trace ID, log ingress/service mesh hoặc log ứng dụng để tìm Pod name và Pod UID.
2. **Xác định ReplicaSet.** Theo owner reference và `pod-template-hash`; đọc Deployment revision của ReplicaSet.
3. **Đọc Pod template.** Xác định tên ConfigMap/Secret, key, volume mount, external config endpoint/profile và revision annotation.
4. **Đối chiếu metadata nguồn.** Ghi tên, UID, resourceVersion, creationTimestamp và config revision annotation của ConfigMap/Secret; không đọc giá trị Secret.
5. **Xác định cách cấp.** Nếu dùng env, đối chiếu thời điểm tạo container; nếu dùng volume, kiểm tra file projection và `subPath`; nếu dùng external service, xem provider revision.
6. **Hỏi ứng dụng đang nạp revision nào.** Dùng endpoint/metric trạng thái cấu hình an toàn hoặc log `configuration_loaded`.
7. **So sánh các replica.** Lập bảng Pod UID, image digest, Deployment revision, config revision, thời điểm nạp và trạng thái reload.
8. **Chọn biện pháp khắc phục.** Có thể hoàn tất rollout, tạo Pod mới, chuyển sang object versioned hoặc reload ứng dụng theo quy trình đã kiểm thử.
9. **Xác minh sau khắc phục.** Tất cả replica đủ điều kiện phục vụ phải báo cùng config revision mong muốn; theo dõi lỗi và latency trước khi kết thúc sự cố.

Các lệnh hữu ích:

```bash
# Xem Deployment và rollout
kubectl rollout status deployment/orders-api -n production
kubectl rollout history deployment/orders-api -n production

# Xem ReplicaSet và revision
kubectl get rs -n production -l app=orders-api -o wide

# Xem Pod cùng template hash
kubectl get pods -n production -l app=orders-api \
  -L pod-template-hash

# Xem annotation revision của ConfigMap
kubectl get cm orders-config-v5 -n production \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion,REVISION:.metadata.annotations.platform\.example\.com/config-revision

# Xem metadata Secret mà không in data
kubectl get secret orders-db-v3 -n production \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,RESOURCE_VERSION:.metadata.resourceVersion,CREATED:.metadata.creationTimestamp
```

Không dùng lệnh xuất toàn bộ Secret hoặc environment của process để so sánh. So sánh revision ID và trạng thái nạp cấu hình là đủ cho truy vết thông thường.

## 12. Tình huống thực hành: một phần replica vẫn dùng cấu hình cũ

Deployment `orders-api` có ba replica, cùng image digest `sha256:abc...`. Hai Pod báo `config_revision=orders-v6`, một Pod báo `config_revision=orders-v5`. Request đi vào Pod cũ thỉnh thoảng kết nối tới database endpoint đã ngừng hoạt động.

Điều tra cho thấy:

- Deployment đã được cập nhật để tham chiếu ConfigMap `orders-config-v6`.
- Hai Pod mới thuộc ReplicaSet revision 8 và báo đã nạp `orders-v6`.
- Pod còn lại thuộc ReplicaSet revision 7, chưa bị thay thế do rollout chưa hoàn tất.
- ConfigMap `orders-config-v5` vẫn tồn tại để phục vụ rollback; Pod cũ tiếp tục tham chiếu object này.
- Log ứng dụng ghi revision lúc startup nên có thể xác định chính xác Pod đang dùng cấu hình nào.

Cách xử lý:

1. Kiểm tra lý do rollout chưa hoàn tất, ví dụ readiness probe hoặc Pod disruption constraints.
2. Xác minh `orders-v6` đã được kiểm tra và database endpoint mới hoạt động.
3. Khắc phục nguyên nhân rollout bị chặn theo chính sách vận hành.
4. Theo dõi Pod cũ được thay thế và replica mới đạt Ready.
5. Xác minh tất cả Pod đang phục vụ báo `orders-v6`.
6. Giữ `orders-v5` trong thời gian rollback theo retention policy; chỉ dọn sau khi hết thời gian cần thiết.

Nếu cả ba Pod đều thuộc cùng ReplicaSet nhưng một Pod vẫn báo revision cũ, cần kiểm tra ứng dụng có reload thành công không, file mount đã cập nhật chưa hoặc process đang giữ last-known-good. ReplicaSet revision giống nhau không bảo đảm process đã nạp cùng một cấu hình nếu nguồn cấu hình thay đổi ngoài Pod template.

## 13. Rollback cấu hình đúng cách

`kubectl rollout undo deployment/orders-api` khôi phục Pod template của một revision trước. Lệnh này không tự khôi phục nội dung ConfigMap hoặc Secret mutable đã bị sửa tại cùng tên, cũng không hoàn tác cấu hình đã lấy từ external config service.

Để rollback có thể tái lập:

- Dùng ConfigMap/Secret versioned và immutable.
- Giữ các version cũ trong thời gian retention.
- Gắn config revision rõ ràng vào Pod template.
- Ghi nhận external config snapshot/version nếu ứng dụng lấy cấu hình động.
- Kiểm tra tính tương thích giữa image và config revision trước khi rollback.
- Xác minh ứng dụng đã nạp revision cần khôi phục, không chỉ xác minh Deployment rollout hoàn tất.

Rollback image và rollback config cần được xem là một thao tác phối hợp nếu hai phần có phụ thuộc schema hoặc giao thức. Ví dụ, image mới có thể yêu cầu một key cấu hình mới; quay về image cũ nhưng giữ config mới có thể gây lỗi nếu ứng dụng cũ không hiểu key đó.

## 14. Những sai lầm thường gặp

- **Dùng resourceVersion như số version cấu hình:** giá trị này phục vụ API concurrency/watch, không phải nhãn version nghiệp vụ.
- **Chỉ xem Deployment revision:** không phát hiện thay đổi nội dung ConfigMap/Secret mutable hoặc revision từ external service.
- **Chỉ xem tên ConfigMap:** object cùng tên có thể đã bị sửa nhiều lần.
- **Cho rằng file mới đồng nghĩa process mới:** ứng dụng có thể chưa reload và vẫn giữ cấu hình cũ trong bộ nhớ.
- **Cho rằng rollout undo khôi phục mọi cấu hình:** lệnh chỉ khôi phục Pod template, không khôi phục dữ liệu của object mutable hoặc provider ngoài.
- **Ghi secret hoặc hash secret vào annotation/log:** làm lộ dữ liệu hoặc tạo điều kiện dò đoán.
- **So sánh Pod name mà bỏ qua UID:** Pod có thể bị xóa và tạo lại với tên giống nhau.
- **Dọn ConfigMap/Secret cũ quá sớm:** làm mất khả năng rollback hoặc khiến Pod cũ không khởi động lại được.

## 15. Checklist thiết kế khả năng truy vết

Một workload production nên có tối thiểu:

- Image digest và Deployment revision có thể truy ngược.
- Pod UID, ReplicaSet owner và thời điểm tạo container.
- ConfigMap/Secret version rõ ràng, ưu tiên immutable/versioned name.
- Annotation config revision trên Pod template.
- External provider revision/ETag nếu dùng cấu hình động.
- Ứng dụng ghi nhận revision sau khi nạp và validate thành công.
- Trạng thái reload và thời điểm nạp gần nhất.
- Audit trail từ GitOps/pipeline/API server.
- Chính sách retention cho object cấu hình cũ.
- Quy trình rollback kiểm tra cả image lẫn cấu hình.
- Log, metric và endpoint trạng thái không tiết lộ secret.

## 16. Tự kiểm tra

1. Vì sao Deployment revision không đủ để xác định ConfigMap version mà Pod đang sử dụng?
2. `metadata.resourceVersion` khác `config-revision` do tổ chức đặt như thế nào?
3. Nếu Pod tham chiếu cùng tên ConfigMap nhưng object bị sửa tại chỗ, vì sao không thể chỉ nhìn Pod spec để biết chính xác nội dung process đã nhận?
4. Vì sao environment variables không đổi khi ConfigMap được sửa?
5. Khi ConfigMap volume cập nhật, điều gì quyết định process có dùng nội dung mới hay không?
6. `pod-template-hash` giúp điều tra điều gì và không chứng minh được điều gì?
7. Tại sao không nên đưa hash không khóa của Secret vào annotation?
8. Ứng dụng lấy cấu hình từ external service cần ghi lại những metadata nào để truy vết?
9. `kubectl rollout undo` có khôi phục nội dung ConfigMap mutable không?
10. Khi hai replica cùng image nhưng khác config revision, cần so sánh những dữ liệu nào trước khi kết luận lỗi?

**Gợi ý trả lời:**

1. Deployment revision phản ánh Pod template. Nếu ConfigMap cùng tên thay đổi nội dung mà Pod template không đổi, Deployment không nhất thiết tạo revision mới.
2. `resourceVersion` là token opaque do API server cấp cho watch/concurrency. `config-revision` là định danh có ý nghĩa do pipeline hoặc tổ chức tạo để nhận biết nội dung cấu hình.
3. Pod spec chỉ lưu tên object/key tham chiếu, không lưu snapshot resourceVersion hay nội dung đã được lấy lúc tạo container. Object cùng tên có thể đã đổi sau đó.
4. Environment variables được gán khi container tạo; process đang chạy không nhận bản cập nhật tự động.
5. Kubelet cần cập nhật projected volume; ứng dụng cần đọc lại/reload file thành công. Mount qua subPath không nhận cập nhật tự động.
6. `pod-template-hash` giúp nhóm Pod theo ReplicaSet/Pod template. Nó không nhận diện thay đổi nội dung của object mutable mà template vẫn tham chiếu cùng tên.
7. Secret entropy thấp có thể bị dò bằng cách thử giá trị và so hash. Dùng revision ID opaque hoặc HMAC với khóa được bảo vệ.
8. Ghi provider revision/ETag, profile/environment, thời điểm nhận và áp dụng, validation status và trạng thái cache/last-known-good; tuyệt đối không ghi secret value.
9. Không. `rollout undo` khôi phục Pod template, không tự khôi phục nội dung ConfigMap mutable hay external config service.
10. So sánh Pod UID, ReplicaSet revision, image digest, tên và revision ConfigMap/Secret, thời điểm tạo container, nguồn cấp (env/file/external), thời điểm reload và revision mà process báo đang dùng.
